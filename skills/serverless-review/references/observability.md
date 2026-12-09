# Logging, metrics and alarms

Sources:
Lens: [Centralized and structured logging](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/opex-logging.html),
[Metrics and alerts](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/opex-metrics-and-alerts.html),
[Security › Data protection](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/data-protection.html) ·
[Lambda best practices](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html) ·
Powertools Logger: [Python](https://docs.aws.amazon.com/powertools/python/latest/core/logger/),
[TypeScript](https://docs.aws.amazon.com/powertools/typescript/latest/features/logger/).

## What the docs say

- Lens: "Unstructured logging using print or console.log statements is unfavorable as they are
  difficult to interpret and analyze programmatically". Log JSON with correlation ids and
  request ids, and use Powertools logging.
- Lens: "We strictly advise against sending, logging, and storing unencrypted sensitive data,
  either as part of HTTP request path or query strings, or in the standard output of a Lambda
  function."
- Powertools: logging the incoming event "is disabled by default to prevent sensitive info
  being logged". TS: "The Logger utility must always be instantiated outside the Lambda
  handler."
- Best practices: prefer embedded metric format (EMF) over synchronous `PutMetricData`.
- Lens alarms for Lambda: `Duration`, `Errors`, `Throttles`, `ConcurrentExecutions`;
  `IteratorAge` for streams; `DeadLetterErrors` for async; SQS
  `ApproximateAgeOfOldestMessage`.

## Read for

- **`print` / `console.log`** (checker: `PRINT-LOGGING`, one finding per file with a count).
- **Events or secrets in logs**: `logger.info(event)` on an API handler or authorizer (headers
  carry tokens), `log_event=True` / `logEvent: true` / `POWERTOOLS_LOGGER_LOG_EVENT=true` in
  production, logging a fetched secret or a full DynamoDB item with PII. Medium.
- **No correlation id**: an API handler that never sets one
  (`correlation_id_path=correlation_paths.API_GATEWAY_REST` / `correlationIdSearchFn`), so a
  request can't be followed across functions.
- **Logger built in the handler** (TS) or `inject_lambda_context` missing, so logs lack
  `cold_start` and request id.
- **Synchronous `PutMetricData`** in the hot path instead of EMF / Powertools Metrics.
- **No alarms** for the metrics above in the IaC. If alarms live in another stack, say "not
  checked" rather than calling it missing.

## Bad / good

```python
# bad
def handler(event, context):
    print("event", event)

# good
from aws_lambda_powertools import Logger
from aws_lambda_powertools.logging import correlation_paths

logger = Logger()  # service name from POWERTOOLS_SERVICE_NAME

@logger.inject_lambda_context(correlation_id_path=correlation_paths.API_GATEWAY_REST)
def handler(event, context):
    logger.info("order received", order_id=order_id)
```

```ts
// good
import { Logger } from '@aws-lambda-powertools/logger';
import { injectLambdaContext } from '@aws-lambda-powertools/logger/middleware';
import middy from '@middy/core';

const logger = new Logger();
export const handler = middy(async (event: APIGatewayProxyEvent) => {
  logger.info('order received', { orderId });
}).use(injectLambdaContext(logger));
```
