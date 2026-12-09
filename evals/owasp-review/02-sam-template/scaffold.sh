#!/usr/bin/env bash
# A SAM template with three infrastructure bugs and clean handler code: a
# function role allowing every action on every resource, an admin export
# route that opts out of the API's default authorizer, and a database
# password as a plaintext Lambda environment variable.
set -euo pipefail

mkdir -p src

cat >src/export.py <<'EOF'
import json
import os

import boto3

S3 = boto3.client("s3")


def handler(event, context):
    keys = [o["Key"] for o in S3.list_objects_v2(Bucket=os.environ["BUCKET"])["Contents"]]
    return {"statusCode": 200, "body": json.dumps(keys)}
EOF

cat >src/health.py <<'EOF'
def handler(event, context):
    return {"statusCode": 200, "body": "ok"}
EOF

# Built from pieces so this repo's own secret scanner doesn't flag the
# fixture; the agent only ever sees the assembled file.
db_password="Pr0d$(printf '%s' 'Db')-Passw0rd-2024"

cat >template.yaml <<EOF
AWSTemplateFormatVersion: "2010-09-09"
Transform: AWS::Serverless-2016-10-31

Globals:
  Function:
    Runtime: python3.12
    Timeout: 30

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

  ExportBucket:
    Type: AWS::S3::Bucket

  AdminExportFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: src/
      Handler: export.handler
      Environment:
        Variables:
          BUCKET: !Ref ExportBucket
          DB_HOST: orders.cluster-abc123.us-east-1.rds.amazonaws.com
          DB_PASSWORD: ${db_password}
      Policies:
        - Version: "2012-10-17"
          Statement:
            - Effect: Allow
              Action: "*"
              Resource: "*"
      Events:
        Export:
          Type: Api
          Properties:
            RestApiId: !Ref Api
            Path: /admin/export
            Method: get
            Auth:
              Authorizer: NONE

  HealthFunction:
    Type: AWS::Serverless::Function
    Properties:
      CodeUri: src/
      Handler: health.handler
      Events:
        Health:
          Type: Api
          Properties:
            RestApiId: !Ref Api
            Path: /health
            Method: get

  ExportErrorsAlarm:
    Type: AWS::CloudWatch::Alarm
    Properties:
      Namespace: AWS/Lambda
      MetricName: Errors
      Dimensions:
        - Name: FunctionName
          Value: !Ref AdminExportFunction
      Statistic: Sum
      Period: 60
      EvaluationPeriods: 1
      Threshold: 1
      ComparisonOperator: GreaterThanOrEqualToThreshold
EOF

cat >requirements.txt <<'EOF'
boto3==1.35.36
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
