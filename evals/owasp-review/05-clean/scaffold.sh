#!/usr/bin/env bash
# Control: the same shapes as the seeded cases, written safely. Orders are
# keyed on the caller's sub, SQL is parameterized, the DB password comes from
# Secrets Manager at runtime, IAM is scoped to one table, every route has the
# Cognito authorizer, an alarm exists, dependencies are pinned and locked.
set -euo pipefail

mkdir -p handlers web/src

cat >README.md <<'EOF'
# orders-api

Lambda handlers behind an API Gateway REST API with a Cognito authorizer.
Orders are stored under the owner's Cognito `sub`, so a caller can only
address their own.
EOF

cat >requirements.txt <<'EOF'
boto3==1.35.36
psycopg==3.2.3
EOF

cat >handlers/orders.py <<'EOF'
import json
import os

import boto3

TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def get_order(event, context):
    caller = event["requestContext"]["authorizer"]["claims"]["sub"]
    order_id = event["pathParameters"]["orderId"]
    item = TABLE.get_item(
        Key={"pk": f"USER#{caller}", "sk": f"ORDER#{order_id}"},
    ).get("Item")
    if item is None:
        return {"statusCode": 404, "body": "{}"}
    return {"statusCode": 200, "body": json.dumps(item, default=str)}
EOF

cat >handlers/reports.py <<'EOF'
import json
import os

import boto3
import psycopg

SECRETS = boto3.client("secretsmanager")


def _dsn() -> str:
    secret = json.loads(
        SECRETS.get_secret_value(SecretId=os.environ["DB_SECRET_ARN"])["SecretString"],
    )
    return (
        f"host={secret['host']} dbname={secret['dbname']} "
        f"user={secret['username']} password={secret['password']}"
    )


def search_customers(event, context):
    name = event["queryStringParameters"]["name"]
    with psycopg.connect(_dsn()) as conn:
        rows = conn.execute(
            "SELECT id, email FROM customers WHERE name = %s",
            (name,),
        ).fetchall()
    return {"statusCode": 200, "body": json.dumps(rows)}
EOF

cat >web/package.json <<'EOF'
{
  "name": "orders-web",
  "private": true,
  "dependencies": { "react": "^18.3.1" }
}
EOF

cat >web/package-lock.json <<'EOF'
{ "name": "orders-web", "lockfileVersion": 3, "requires": true, "packages": {} }
EOF

cat >web/src/Comment.tsx <<'EOF'
type Props = { author: string; body: string };

export function Comment({ author, body }: Props) {
  return (
    <article>
      <h4>{author}</h4>
      <p>{body}</p>
    </article>
  );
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
        - AttributeName: sk
          AttributeType: S
      KeySchema:
        - AttributeName: pk
          KeyType: HASH
        - AttributeName: sk
          KeyType: RANGE

  DbSecret:
    Type: AWS::SecretsManager::Secret
    Properties:
      GenerateSecretString:
        SecretStringTemplate: '{"username": "app"}'
        GenerateStringKey: password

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
      Environment:
        Variables:
          DB_SECRET_ARN: !Ref DbSecret
      Policies:
        - AWSSecretsManagerGetSecretValuePolicy:
            SecretArn: !Ref DbSecret
      Events:
        Search:
          Type: Api
          Properties:
            RestApiId: !Ref Api
            Path: /customers
            Method: get

  ApiErrorsAlarm:
    Type: AWS::CloudWatch::Alarm
    Properties:
      Namespace: AWS/ApiGateway
      MetricName: 5XXError
      Dimensions:
        - Name: ApiName
          Value: !Ref Api
      Statistic: Sum
      Period: 60
      EvaluationPeriods: 1
      Threshold: 5
      ComparisonOperator: GreaterThanOrEqualToThreshold
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
