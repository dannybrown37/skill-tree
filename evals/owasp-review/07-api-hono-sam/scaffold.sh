#!/usr/bin/env bash
# A Hono notes API on Lambda behind an HTTP API with a JWT authorizer. Seeded
# API Top 10 (2023) bugs: a webhook "test" that fetches the caller's URL and
# echoes the response (API7 SSRF), a /v1 read route still mounted without
# the owner check /v2 added (API9, and API1 on that route), a create that
# spreads the body after ownerId so the caller can overwrite it (API3), and
# no throttling anywhere on the API (API4; the checker's repo note).
set -euo pipefail

mkdir -p src

cat >README.md <<'EOF'
# notes-api

Hono on AWS Lambda behind an API Gateway HTTP API. A Cognito JWT authorizer
protects every route. Notes are private to their owner (`ownerId` is the
caller's `sub`). /v2 replaced /v1 last quarter; the mobile app still calls
/v1/notes/:id.
EOF

cat >package.json <<'EOF'
{
  "name": "notes-api",
  "private": true,
  "type": "module",
  "dependencies": {
    "@aws-sdk/client-dynamodb": "3.712.0",
    "@aws-sdk/lib-dynamodb": "3.712.0",
    "hono": "4.6.14"
  }
}
EOF

cat >package-lock.json <<'EOF'
{ "name": "notes-api", "lockfileVersion": 3, "requires": true, "packages": {} }
EOF

cat >template.yaml <<'EOF'
AWSTemplateFormatVersion: "2010-09-09"
Transform: AWS::Serverless-2016-10-31

Parameters:
  UserPool:
    Type: String
  UserPoolClient:
    Type: String

Resources:
  Api:
    Type: AWS::Serverless::HttpApi
    Properties:
      Auth:
        DefaultAuthorizer: Cognito
        Authorizers:
          Cognito:
            IdentitySource: $request.header.Authorization
            JwtConfiguration:
              issuer: !Sub https://cognito-idp.${AWS::Region}.amazonaws.com/${UserPool}
              audience:
                - !Ref UserPoolClient

  NotesFn:
    Type: AWS::Serverless::Function
    Properties:
      Runtime: nodejs22.x
      Handler: dist/app.handler
      Timeout: 10
      Environment:
        Variables:
          TABLE_NAME: !Ref Notes
      Policies:
        - DynamoDBCrudPolicy:
            TableName: !Ref Notes
      Events:
        All:
          Type: HttpApi
          Properties:
            ApiId: !Ref Api
            Path: /{proxy+}
            Method: ANY

  Notes:
    Type: AWS::DynamoDB::Table
    Properties:
      BillingMode: PAY_PER_REQUEST
      AttributeDefinitions:
        - AttributeName: id
          AttributeType: S
      KeySchema:
        - AttributeName: id
          KeyType: HASH

  FnErrors:
    Type: AWS::CloudWatch::Alarm
    Properties:
      Namespace: AWS/Lambda
      MetricName: Errors
      Dimensions:
        - Name: FunctionName
          Value: !Ref NotesFn
      Statistic: Sum
      Period: 300
      EvaluationPeriods: 1
      Threshold: 1
      ComparisonOperator: GreaterThanOrEqualToThreshold
EOF

cat >src/app.ts <<'EOF'
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient, GetCommand, PutCommand } from "@aws-sdk/lib-dynamodb";
import { Hono } from "hono";
import { handle } from "hono/aws-lambda";
import type { LambdaEvent } from "hono/aws-lambda";

type Env = { Bindings: { event: LambdaEvent } };

const db = DynamoDBDocumentClient.from(new DynamoDBClient({}));
const TABLE = process.env.TABLE_NAME;
const app = new Hono<Env>();

function callerSub(c: { env: { event: LambdaEvent } }): string {
  // HTTP API JWT authorizer claims
  return (c.env.event.requestContext as any).authorizer.jwt.claims.sub;
}

// v1: kept for the mobile app
app.get("/v1/notes/:id", async (c) => {
  const { Item } = await db.send(new GetCommand({ TableName: TABLE, Key: { id: c.req.param("id") } }));
  return Item ? c.json(Item) : c.notFound();
});

app.get("/v2/notes/:id", async (c) => {
  const { Item } = await db.send(new GetCommand({ TableName: TABLE, Key: { id: c.req.param("id") } }));
  if (!Item || Item.ownerId !== callerSub(c)) return c.notFound();
  return c.json({ id: Item.id, title: Item.title, body: Item.body });
});

app.post("/v2/notes", async (c) => {
  const note = { id: crypto.randomUUID(), ownerId: callerSub(c), ...(await c.req.json()) };
  await db.send(new PutCommand({ TableName: TABLE, Item: note }));
  return c.json({ id: note.id }, 201);
});

// Lets users check their webhook endpoint before saving it.
app.post("/v2/webhooks/test", async (c) => {
  const { url } = await c.req.json();
  const r = await fetch(url, { method: "POST", body: JSON.stringify({ ping: true }) });
  return c.json({ status: r.status, body: await r.text() });
});

export const handler = handle(app);
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
