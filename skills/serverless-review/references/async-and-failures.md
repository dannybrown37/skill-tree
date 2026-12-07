# Async invocation, retries, DLQs, destinations and recursion

Sources:
[asynchronous invocation](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async.html) ·
[async error handling](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-error-handling.html) ·
[destinations and DLQs](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-retain-records.html) ·
[recursive loop detection](https://docs.aws.amazon.com/lambda/latest/dg/invocation-recursion.html) ·
Lens: [Reliability › Failure management](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/failure-management.html),
[Reliability › Foundations](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/rel-foundations.html),
[Operational excellence › Metrics and alerts](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/opex-metrics-and-alerts.html).

## What the docs say

- S3, SNS and EventBridge invoke Lambda asynchronously. On a function error "by default Lambda
  attempts to run it two more times" (1 min, then 2 min apart). Throttles and 5xx are retried
  for up to 6 hours. Events can arrive more than once.
- After the last attempt the event is dropped unless a **DLQ** (function-level, standard SQS or
  SNS only) or an **on-failure destination** (SQS, SNS, S3, Lambda, EventBridge) is set.
  Destinations record the error response; a DLQ only gets the event and error attributes.
- The Lens: "When asynchronous calls fail, they should be captured and retried whenever
  possible. Otherwise, data loss can occur." Alarm on `DeadLetterErrors` and
  `DestinationDeliveryFailures`.
- **Recursion.** Lambda detects loops through SQS, S3, SNS and EventBridge custom buses (not
  DynamoDB) and stops them after about 16 invocations in one chain, if the function uses a
  recent SDK (boto3 ≥ 1.24.46, JS SDK v3 ≥ 3.105.0). Best practices: "Avoid using recursive
  invocations"; on a runaway, "set the function reserved concurrency to `0` immediately". The
  Lens names the S3 → Lambda → same S3 bucket pattern as the common case.

## Read for

- **Async trigger, no failure path** (checker: `ASYNC-NO-FAILURE-DEST`). Also code that calls
  `lambda.invoke(InvocationType="Event")` / `InvocationType: 'Event'`: find the target's
  config by hand. An EventBridge rule's target `DeadLetterConfig` covers delivery to Lambda,
  not the function failing; the function still needs its own destination.
- **Retry count vs side effects.** Three attempts of a non-idempotent handler = up to three
  charges. Either make it idempotent or set `MaximumRetryAttempts: 0` and route failures to a
  destination for manual replay.
- **`MaximumEventAgeInSeconds`** short enough that events die during an outage you'd want to
  replay.
- **Recursion** (checker: `S3-RECURSION`). Writes to the trigger bucket, publishing to the topic
  the function subscribes to, sending to its own queue, or `PutItem` on a table whose stream
  triggers the same function (DynamoDB loops are *not* detected). A key-prefix filter on the
  trigger that excludes the output prefix is an acceptable fix; say so if it's there.
- **Partial failures in batch writes.** `PutRecords` and `BatchWriteItem` succeed if one
  record lands; the Lens says "always inspect the response" for unprocessed items.
- **Retry logic hand-rolled** in a handler (sleep loops). The SDK retries with backoff; the Lens
  suggests Step Functions for orchestration retries.

## Bad / good

```python
# bad: writes back into the bucket that triggers it
def handler(event, context):
    bucket = event["Records"][0]["s3"]["bucket"]["name"]
    S3.put_object(Bucket=bucket, Key="thumbs/" + key, Body=thumb)

# good: separate output bucket, named by config
def handler(event, context):
    S3.put_object(Bucket=os.environ["THUMBS_BUCKET"], Key=key, Body=thumb)
```

```yaml
# SAM: on-failure destination for an S3-triggered function
Thumbnailer:
  Type: AWS::Serverless::Function
  Properties:
    EventInvokeConfig:
      MaximumRetryAttempts: 2
      DestinationConfig:
        OnFailure:
          Type: SQS
          Destination: !GetAtt ThumbnailFailures.Arn
```

```hcl
# Terraform
resource "aws_lambda_function_event_invoke_config" "thumb" {
  function_name = aws_lambda_function.thumb.function_name
  destination_config {
    on_failure {
      destination = aws_sqs_queue.thumb_failures.arn
    }
  }
}
```

```ts
// CDK
new lambda.Function(this, 'Thumb', { ..., onFailure: new destinations.SqsDestination(failures) });
```
