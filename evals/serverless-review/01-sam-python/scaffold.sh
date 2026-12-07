#!/usr/bin/env bash
# A SAM order pipeline in Python. Seeded: the SQS worker's 60s timeout equals
# its queue's 60s visibility timeout, the mapping has no
# ReportBatchItemFailures and the queue no DLQ, the worker builds its boto3
# client inside the handler and logs with print, and the payment step charges
# a card once per delivery with no idempotency key (only reading finds that).
set -euo pipefail

mkdir -p src

cat >README.md <<'EOF'
# order-pipeline

API Gateway puts orders on the `Orders` queue; `OrderWorker` saves each one
and charges the customer through the payments API.
EOF

cat >template.yaml <<'EOF'
AWSTemplateFormatVersion: '2010-09-09'
Transform: AWS::Serverless-2016-10-31
Description: Order pipeline

Globals:
  Function:
    Runtime: python3.12
    MemorySize: 512

Resources:
  Orders:
    Type: AWS::SQS::Queue
    Properties:
      VisibilityTimeout: 60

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

  OrderWorker:
    Type: AWS::Serverless::Function
    Properties:
      Handler: worker.handler
      CodeUri: src/
      Timeout: 60
      Environment:
        Variables:
          TABLE_NAME: !Ref OrdersTable
          PAYMENTS_URL: https://payments.internal.example/charges
      Policies:
        - DynamoDBWritePolicy:
            TableName: !Ref OrdersTable
      Events:
        FromOrders:
          Type: SQS
          Properties:
            Queue: !GetAtt Orders.Arn
            BatchSize: 10
EOF

cat >src/worker.py <<'EOF'
import json
import os
import urllib.request

import boto3


def charge(order):
    body = json.dumps(
        {"customer": order["customer_id"], "amount_cents": order["total_cents"]},
    ).encode()
    request = urllib.request.Request(
        os.environ["PAYMENTS_URL"],
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        return json.load(response)["charge_id"]


def handler(event, context):
    table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    for record in event["Records"]:
        order = json.loads(record["body"])
        print("processing order", order["order_id"])
        charge_id = charge(order)
        table.put_item(
            Item={
                "pk": f"ORDER#{order['order_id']}",
                "charge_id": charge_id,
                "status": "PAID",
            },
        )
    return {"processed": len(event["Records"])}
EOF
