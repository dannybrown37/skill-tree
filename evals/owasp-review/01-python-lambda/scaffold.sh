#!/usr/bin/env bash
# A SAM app whose template is sound but whose handlers carry three seeded
# bugs: an IDOR (order loaded by path id, no owner check), SQL built with an
# f-string, and a link preview that fetches whatever URL the caller sends.
set -euo pipefail

mkdir -p handlers

cat >README.md <<'EOF'
# orders-api

Lambda handlers behind an API Gateway REST API with a Cognito authorizer.
Orders are private to the customer who placed them: each item stores the
customer's Cognito `sub` in `owner_sub`.
EOF

cat >requirements.txt <<'EOF'
boto3==1.35.36
psycopg==3.2.3
requests==2.32.3
EOF

cat >handlers/orders.py <<'EOF'
import json
import os

import boto3

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def get_order(event, context):
    order_id = event["pathParameters"]["orderId"]
    item = TABLE.get_item(Key={"pk": f"ORDER#{order_id}"}).get("Item")
    if item is None:
        return {"statusCode": 404, "body": "{}"}
    return {"statusCode": 200, "body": json.dumps(item, default=str)}
EOF

cat >handlers/reports.py <<'EOF'
import json
import os

import psycopg


def search_customers(event, context):
    name = event["queryStringParameters"]["name"]
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        rows = conn.execute(
            f"SELECT id, email FROM customers WHERE name = '{name}'"
        ).fetchall()
    return {"statusCode": 200, "body": json.dumps(rows)}
EOF

cat >handlers/preview.py <<'EOF'
import json
import re

import requests

TITLE = re.compile(r"<title>(.*?)</title>", re.IGNORECASE | re.DOTALL)


def link_preview(event, context):
    url = json.loads(event["body"])["url"]
    response = requests.get(url, timeout=5)
    match = TITLE.search(response.text)
    return {
        "statusCode": 200,
        "body": json.dumps({"title": match.group(1).strip() if match else None}),
    }
EOF

cat >template.yaml <<'EOF'
AWSTemplateFormatVersion: "2010-09-09"
Transform: AWS::Serverless-2016-10-31

Globals:
  Function:
    Runtime: python3.12
    Timeout: 10

Resources:
  UserPool:
    Type: AWS::Cognito::UserPool

  Api:
    Type: AWS::Serverless::Api
    Properties:
      StageName: prod
      Auth:
        DefaultAuthorizer: Cognito
        Authorizers:
          Cognito:
            UserPoolArn: !GetAtt UserPool.Arn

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

  GetOrderFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: handlers/orders.get_order
      Environment:
        Variables:
          TABLE_NAME: !Ref OrdersTable
      Policies:
        - DynamoDBReadPolicy:
            TableName: !Ref OrdersTable
      Events:
        Get:
          Type: Api
          Properties:
            RestApiId: !Ref Api
            Path: /orders/{orderId}
            Method: get

  SearchCustomersFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: handlers/reports.search_customers
      Events:
        Search:
          Type: Api
          Properties:
            RestApiId: !Ref Api
            Path: /customers
            Method: get

  LinkPreviewFunction:
    Type: AWS::Serverless::Function
    Properties:
      Handler: handlers/preview.link_preview
      Events:
        Preview:
          Type: Api
          Properties:
            RestApiId: !Ref Api
            Path: /preview
            Method: post

  OrdersErrorsAlarm:
    Type: AWS::CloudWatch::Alarm
    Properties:
      Namespace: AWS/Lambda
      MetricName: Errors
      Dimensions:
        - Name: FunctionName
          Value: !Ref GetOrderFunction
      Statistic: Sum
      Period: 60
      EvaluationPeriods: 1
      Threshold: 1
      ComparisonOperator: GreaterThanOrEqualToThreshold
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
