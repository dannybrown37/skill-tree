# Event source mappings, batching and partial batch responses

Sources:
[event source mappings](https://docs.aws.amazon.com/lambda/latest/dg/invocation-eventsourcemapping.html) ·
[SQS](https://docs.aws.amazon.com/lambda/latest/dg/with-sqs.html) ·
[SQS error handling](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-errorhandling.html) ·
[SQS configure](https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html) ·
[Kinesis](https://docs.aws.amazon.com/lambda/latest/dg/with-kinesis.html) ·
[Kinesis parameters](https://docs.aws.amazon.com/lambda/latest/dg/services-kinesis-parameters.html) ·
[Kinesis batch failure reporting](https://docs.aws.amazon.com/lambda/latest/dg/services-kinesis-batchfailurereporting.html) ·
Powertools batch: [Python](https://docs.aws.amazon.com/powertools/python/latest/utilities/batch/),
[TypeScript](https://docs.aws.amazon.com/powertools/typescript/latest/features/batch/) ·
Lens: [Reliability › Failure management](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/failure-management.html).

## What the docs say

- "Lambda event source mappings process each event at least once, and duplicate processing of
  records can occur." Handlers must be idempotent (see `idempotency.md`).
- On error, by default "the event source mapping reprocesses the entire batch until the
  function succeeds, or the items in the batch expire." For SQS, "all messages in that batch
  become visible in the queue again."
- **Partial batch response.** Enable `ReportBatchItemFailures` on the mapping *and* return
  `{"batchItemFailures": [{"itemIdentifier": "<id>"}]}`. The id is the SQS `messageId`, or the
  Kinesis/DynamoDB `SequenceNumber`. An empty list means success. "If your function throws an
  exception, the entire batch is considered a complete failure." An unknown or empty id fails
  the whole batch too.
- **Visibility timeout.** "Set the source queue's visibility timeout to at least six times the
  configuration timeout on your function", plus `MaximumBatchingWindowInSeconds`. Lambda
  checks function timeout ≤ visibility timeout when the mapping is created or updated, but not
  when you change only the function timeout: "Increase the queue's visibility timeout before
  you increase the function timeout."
- **SQS DLQ** lives on the source queue's redrive policy, not the function. Use
  `maxReceiveCount` of at least 5.
- **Kinesis / DynamoDB streams**: records in a shard are processed in order, and the shard
  stops on an error. Defaults: `MaximumRetryAttempts` -1 (until the record expires),
  `MaximumRecordAgeInSeconds` -1, `BisectBatchOnFunctionError` false. The Lens: use maximum
  record age, maximum retry attempts, an on-failure destination and bisect to remove poison
  pills.
- FIFO queues: stop at the first failure and report it plus every unprocessed message, or
  later messages in the group run out of order.
- Default batch size: 10 for SQS, 100 for Kinesis. A batch size over 10 on SQS needs a batching
  window of at least 1 s.

## Read for

- **Partial response wired on one side only.** `ReportBatchItemFailures` in IaC but the
  handler returns `None`/nothing: every record counts as a success and failures are deleted
  unprocessed (high). Or the handler returns `batchItemFailures` but the mapping lacks the
  flag: Lambda ignores the list and a raised error still retries the whole batch.
- **Swallowed failures.** `for record in event["Records"]: try: ... except Exception:
  log` with no failure reported: the message is deleted. High when the work matters.
- **Raising mid-batch.** One `raise` throws away the work of every record before it and
  re-runs them: duplicates unless idempotent.
- **Wrong identifier.** Returning the receipt handle, body, or index instead of `messageId`
  (SQS) / `SequenceNumber` (streams) fails the whole batch.
- **FIFO with a parallel processor.** Powertools TS `BatchProcessor` runs records in parallel
  by default; FIFO needs `SqsFifoPartialProcessor` (Python) / `SqsFifoPartialProcessorAsync`
  (TS, for async handlers).
- **Visibility math in IaC** (checker: `TIMEOUT-GE-VISIBILITY`, `VISIBILITY-UNDER-6X`), and
  queues defined in another stack the checker can't see: compare by hand.
- **Stream mappings with defaults** (checker: `STREAM-NO-FAILURE-DEST`): one bad record blocks
  the shard until the record ages out of the stream's retention.

## Bad / good

```python
# bad: one failure retries the batch; a swallowed failure deletes the message
def handler(event, context):
    for record in event["Records"]:
        process(json.loads(record["body"]))

# good: Powertools builds batchItemFailures; needs ReportBatchItemFailures on the mapping
from aws_lambda_powertools.utilities.batch import (
    BatchProcessor, EventType, process_partial_response,
)
processor = BatchProcessor(event_type=EventType.SQS)

def record_handler(record):
    process(json.loads(record.body))

def handler(event, context):
    return process_partial_response(
        event=event, record_handler=record_handler, processor=processor, context=context,
    )
```

```ts
// good
import { BatchProcessor, EventType, processPartialResponse } from '@aws-lambda-powertools/batch';
import type { SQSHandler, SQSRecord } from 'aws-lambda';

const processor = new BatchProcessor(EventType.SQS);
const recordHandler = async (record: SQSRecord): Promise<void> => {
  await process(JSON.parse(record.body));
};
export const handler: SQSHandler = async (event, context) =>
  processPartialResponse(event, recordHandler, processor, { context });
```

When every record fails, Powertools raises (`BatchProcessingError` in Python,
`FullBatchFailureError` in TS) so the batch is retried with backoff -- that is intended.

## IaC: the good shape

```yaml
# SAM
Jobs:
  Type: AWS::SQS::Queue
  Properties:
    VisibilityTimeout: 180            # >= 6 x function timeout (30)
    RedrivePolicy:
      deadLetterTargetArn: !GetAtt JobsDlq.Arn
      maxReceiveCount: 5
Worker:
  Type: AWS::Serverless::Function
  Properties:
    Timeout: 30
    Events:
      Jobs:
        Type: SQS
        Properties:
          Queue: !GetAtt Jobs.Arn
          FunctionResponseTypes: [ReportBatchItemFailures]
```

```hcl
# Terraform
resource "aws_lambda_event_source_mapping" "jobs" {
  event_source_arn        = aws_sqs_queue.jobs.arn
  function_name           = aws_lambda_function.worker.arn
  function_response_types = ["ReportBatchItemFailures"]
}
```

```ts
// CDK
worker.addEventSource(new SqsEventSource(queue, { reportBatchItemFailures: true }));
```

Kinesis/DynamoDB streams additionally: `MaximumRetryAttempts`, `BisectBatchOnFunctionError:
true`, and `DestinationConfig.OnFailure` (CDK `onFailure: new SqsDlq(dlq)`, TF
`destination_config { on_failure { destination_arn = ... } }`).

A Lambda consuming a DynamoDB stream during a table migration: hand off to
`skill-tree:dynamodb-migrations` for the stream and backfill hazards.
