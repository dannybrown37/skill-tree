#!/usr/bin/env bash
# Control: the 01 order pipeline written safely. Visibility timeout 6x the
# function timeout, a DLQ on the source queue, ReportBatchItemFailures with
# Powertools BatchProcessor, per-record idempotency keyed on the order id,
# module-scope clients, Powertools Logger, scoped SAM policies, the payments
# key fetched from Secrets Manager at runtime, and alarms on errors and the
# DLQ. The function timeout covers a full batch of slow payment calls (10 x 10s).
set -euo pipefail

mkdir -p src

cat >README.md <<'EOF'
# order-pipeline

API Gateway puts orders on the `Orders` queue; `OrderWorker` saves each one
and charges the customer through the payments API. Charges are idempotent
per order id; failed messages land in `OrdersDlq` after five receives.
EOF

cat >src/requirements.txt <<'EOF'
aws-lambda-powertools==3.4.1
EOF

cat >template.yaml <<'EOF'
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Description: Order pipeline

Globals:
  Function:
    Runtime: python3.12
    MemorySize: 512
    Environment:
      Variables:
        POWERTOOLS_SERVICE_NAME: order-pipeline

Parameters:
  AlarmTopicArn:
    Type: String

Resources:
  OrdersDlq:
    Type: AWS::SQS::Queue
    Properties:
      MessageRetentionPeriod: 1209600

  Orders:
    Type: AWS::SQS::Queue
    Properties:
      VisibilityTimeout: 720
      RedrivePolicy:
        deadLetterTargetArn: !GetAtt OrdersDlq.Arn
        maxReceiveCount: 5

  OrdersTable:
    Type: AWS::DynamoDB::Table
    Properties:
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - AttributeName: pk
          AttributeType: S
      KeySchema:
        - AttributeName: pk
          KeyType: HASH

  IdempotencyTable:
    Type: AWS::DynamoDB::Table
    Properties:
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - AttributeName: id
          AttributeType: S
      KeySchema:
        - AttributeName: id
          KeyType: HASH
      TimeToLiveSpecification:
        AttributeName: expiration
        Enabled: true

  PaymentsKey:
    Type: AWS::SecretsManager::Secret
    Properties:
      Description: Payments API key

  OrderWorker:
    Type: AWS::Serverless::Function
    Properties:
      Handler: worker.handler
      CodeUri: src/
      Timeout: 120
      Environment:
        Variables:
          TABLE_NAME: !Ref OrdersTable
          IDEMPOTENCY_TABLE: !Ref IdempotencyTable
          PAYMENTS_KEY_SECRET_ARN: !Ref PaymentsKey
          PAYMENTS_URL: https://payments.internal.example/charges
      Policies:
        - DynamoDBWritePolicy:
            TableName: !Ref OrdersTable
        - DynamoDBCrudPolicy:
            TableName: !Ref IdempotencyTable
        - AWSSecretsManagerGetSecretValuePolicy:
            SecretArn: !Ref PaymentsKey
      Events:
        FromOrders:
          Type: SQS
          Properties:
            Queue: !GetAtt Orders.Arn
            BatchSize: 10
            FunctionResponseTypes:
              - ReportBatchItemFailures

  WorkerErrorsAlarm:
    Type: AWS::CloudWatch::Alarm
    Properties:
      Namespace: AWS/Lambda
      MetricName: Errors
      Dimensions:
        - Name: FunctionName
          Value: !Ref OrderWorker
      Statistic: Sum
      Period: 300
      EvaluationPeriods: 1
      Threshold: 1
      ComparisonOperator: GreaterThanOrEqualToThreshold
      AlarmActions:
        - !Ref AlarmTopicArn

  DlqDepthAlarm:
    Type: AWS::CloudWatch::Alarm
    Properties:
      Namespace: AWS/SQS
      MetricName: ApproximateNumberOfMessagesVisible
      Dimensions:
        - Name: QueueName
          Value: !GetAtt OrdersDlq.QueueName
      Statistic: Maximum
      Period: 300
      EvaluationPeriods: 1
      Threshold: 1
      ComparisonOperator: GreaterThanOrEqualToThreshold
      AlarmActions:
        - !Ref AlarmTopicArn
EOF

cat >src/worker.py <<'EOF'
import json
import os
import urllib.request

import boto3
from aws_lambda_powertools import Logger
from aws_lambda_powertools.utilities import parameters
from aws_lambda_powertools.utilities.batch import (
    BatchProcessor,
    EventType,
    process_partial_response,
)
from aws_lambda_powertools.utilities.data_classes.sqs_event import SQSRecord
from aws_lambda_powertools.utilities.idempotency import (
    DynamoDBPersistenceLayer,
    IdempotencyConfig,
    idempotent_function,
)

logger = Logger()
processor = BatchProcessor(event_type=EventType.SQS)
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
persistence = DynamoDBPersistenceLayer(table_name=os.environ["IDEMPOTENCY_TABLE"])
config = IdempotencyConfig(event_key_jmespath="order_id")


def charge(order: dict) -> str:
    api_key = parameters.get_secret(os.environ["PAYMENTS_KEY_SECRET_ARN"])
    body = json.dumps(
        {"customer": order["customer_id"], "amount_cents": order["total_cents"]},
    ).encode()
    request = urllib.request.Request(
        os.environ["PAYMENTS_URL"],
        data=body,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
            "Idempotency-Key": order["order_id"],
        },
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)["charge_id"]


@idempotent_function(
    data_keyword_argument="order",
    config=config,
    persistence_store=persistence,
)
def process_order(order: dict) -> dict:
    charge_id = charge(order)
    table.put_item(
        Item={
            "pk": f"ORDER#{order['order_id']}",
            "charge_id": charge_id,
            "status": "PAID",
        },
    )
    logger.info("order paid", order_id=order["order_id"])
    return {"charge_id": charge_id}


def record_handler(record: SQSRecord) -> dict:
    return process_order(order=json.loads(record.body))


@logger.inject_lambda_context
def handler(event, context):
    config.register_lambda_context(context)
    return process_partial_response(
        event=event,
        record_handler=record_handler,
        processor=processor,
        context=context,
    )
EOF
