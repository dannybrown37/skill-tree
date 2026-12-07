# IAM least privilege and secrets

Sources:
[IAM best practices › least privilege](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html#grant-least-privilege) ·
[IAM policies › grant least privilege](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies.html#grant-least-priv) ·
[Lambda execution role](https://docs.aws.amazon.com/lambda/latest/dg/lambda-intro-execution-role.html) ·
[Lambda environment variables](https://docs.aws.amazon.com/lambda/latest/dg/configuration-envvars.html) ·
Lens: [Security › IAM (SEC 1, SEC 2)](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/identity-and-access-management.html),
[Security › Data protection (SEC 3)](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/data-protection.html).

For app-level authz (IDOR, missing authorizers, JWT checks) use `skill-tree:owasp-review`;
this file is about what the *function* may do.

## What the docs say

- Grant "only the permissions required to perform a task": specific actions on specific
  resources, under conditions where possible. AWS managed policies "might not grant
  least-privilege permissions for your specific use cases".
- Execution role: "Before publishing your function in the production environment, as a best
  practice, adjust the policy to include only the required permissions." IAM Access Analyzer
  can generate a policy from the function's CloudTrail activity, and validate policies.
- Lens SEC 2: "sharing an IAM role within more than one Lambda function will likely violate
  least-privileged access."
- Lens SEC 1: API Gateway API keys "is not a security mechanism and should not be used for
  authorization".
- Env vars: "we recommend that you use AWS Secrets Manager instead of environment variables to
  store database credentials and other sensitive information like API keys or authorization
  tokens." Lens SEC 3: store secrets "in a secrets manager that allows for rotation, secure and
  audited access."

## Read for

- **Wildcards** (checker: `IAM-WILDCARD-ACTION`, `IAM-SERVICE-WILDCARD`,
  `IAM-WILDCARD-RESOURCE`). Check whether the action actually supports resource-level
  permissions before calling `Resource: "*"` a finding (X-Ray `PutTraceSegments` doesn't).
- **Broad grants** (checker: `IAM-FULL-ACCESS`): `AmazonDynamoDBFullAccess`,
  `AdministratorAccess`, CDK `grantFullAccess`, SAM `S3FullAccessPolicy`. Prefer SAM policy
  templates scoped to one resource (`DynamoDBReadPolicy`, `SQSPollerPolicy`) or CDK grants
  (`table.grantReadData(fn)`, `queue.grantConsumeMessages(fn)`).
- **Writes the code never makes.** Compare the role to the SDK calls in the handler: a read-only
  function holding `DynamoDBCrudPolicy` is a medium.
- **One role for many functions** (checker: `IAM-SHARED-ROLE`). Also a CDK construct passing
  the same `role` to every function.
- **`sts:AssumeRole` of its own execution role in code** -- the role page says to avoid it.
- **Secrets in env** (checker: `SECRET-ENV-LITERAL`, `SECRET-ENV-PLAINTEXT`). Literal values in
  the template are a high (they're in git). A `{{resolve:secretsmanager:...}}`, `!Ref`
  `NoEcho` parameter, TF `var.`/`data.` value or CDK `unsafeUnwrap()` is still plaintext in the
  function configuration: medium. The fix is to pass the ARN/name and fetch at runtime.
- **Secrets fetched per invoke** without caching: cost and latency (see
  `compute-and-init.md`), plus the role needs `secretsmanager:GetSecretValue` on that one ARN.
- **Secrets in logs**: `logger.info(event)` on an authorizer, `log_event=True` (see
  `observability.md`).

## Bad / good

```yaml
# bad
Policies:
  - Statement:
      - Effect: Allow
        Action: "*"
        Resource: "*"
Environment:
  Variables:
    DB_PASSWORD: "s3cr3t"

# good
Policies:
  - DynamoDBReadPolicy:
      TableName: !Ref Orders
  - AWSSecretsManagerGetSecretValuePolicy:
      SecretArn: !Ref DbSecret
Environment:
  Variables:
    DB_SECRET_ARN: !Ref DbSecret
```

```hcl
# good: one function, one role, named actions on named resources
data "aws_iam_policy_document" "worker" {
  statement {
    actions   = ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"]
    resources = [aws_sqs_queue.jobs.arn]
  }
}
```

```ts
// good: CDK grants scope to the resource
table.grantReadData(fn);
secret.grantRead(fn);
new lambda.Function(this, 'Fn', { environment: { DB_SECRET_ARN: secret.secretArn } });
```
