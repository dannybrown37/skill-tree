# Idempotency

Sources:
[Lambda best practices](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html) ("Write
idempotent code") ·
[event source mappings](https://docs.aws.amazon.com/lambda/latest/dg/invocation-eventsourcemapping.html)
("process each event at least once") ·
[async error handling](https://docs.aws.amazon.com/lambda/latest/dg/invocation-async-error-handling.html) ·
Powertools idempotency: [Python](https://docs.aws.amazon.com/powertools/python/latest/utilities/idempotency/),
[TypeScript](https://docs.aws.amazon.com/powertools/typescript/latest/features/idempotency/).

## Why it's the top reading check

Every SQS, Kinesis, DynamoDB-stream, S3, SNS and EventBridge invocation can be delivered more
than once, and async invokes retry twice on error. A handler is safe only if running it twice
on the same event has the effect of running it once. No regex sees this; read each handler's
side effects.

## Read for

- **External side effects with no idempotency key**: charging a card, sending an email/SMS,
  calling a partner API, publishing an event. Pass the provider's idempotency key (derived from
  the event/message id) or gate with Powertools idempotency.
- **Non-idempotent writes**: `UpdateItem ... ADD count :one`, `INSERT` without a unique key,
  appending to a list. A conditional write (`attribute_not_exists(pk)`) keyed on the event id is
  often enough -- key design questions go to `skill-tree:dynamodb-modeling`.
- **The wrong key.** Hashing the whole API Gateway event (headers include a timestamp and
  request id, so every retry looks new). Key on the business identity: `order_id`, the body,
  the SQS `messageId` for queue consumers.
- **Idempotency on a batch handler, not per record.** Decorate the record handler
  (`idempotent_function` / `makeIdempotent` on the record function), or one failed record
  re-runs the rest.
- **Lambda timeouts.** If the function times out mid-work, the record stays `INPROGRESS` until
  its in-progress expiry. Python `idempotent_function` and TS `makeIdempotent` on a non-handler
  function need `config.register_lambda_context(context)` /
  `config.registerLambdaContext(context)` so that expiry tracks the remaining time.
- **Expiry window shorter than redelivery.** Default record expiry is one hour
  (`expires_after_seconds` / `expiresAfterSeconds`). An SQS message with a long retention and
  redrive can come back after that.
- **Persistence table missing**, or IAM on it missing `GetItem`/`PutItem`/`UpdateItem`/
  `DeleteItem`. Default layout: partition key `id`, TTL attribute `expiration`.

## Bad / good

```python
# bad: a retry charges twice
def handler(event, context):
    order = json.loads(event["body"])
    stripe.Charge.create(amount=order["amount"], source=order["token"])

# good
from aws_lambda_powertools.utilities.idempotency import (
    DynamoDBPersistenceLayer, IdempotencyConfig, idempotent,
)
persistence = DynamoDBPersistenceLayer(table_name=os.environ["IDEMPOTENCY_TABLE"])
config = IdempotencyConfig(event_key_jmespath="powertools_json(body).order_id")

@idempotent(config=config, persistence_store=persistence)
def handler(event, context):
    ...
```

Per record in a batch (Python), as in the Powertools docs, keyed on `messageId`:

```python
processor = BatchProcessor(event_type=EventType.SQS)
config = IdempotencyConfig(event_key_jmespath="messageId")

@idempotent_function(data_keyword_argument="record", config=config, persistence_store=persistence)
def record_handler(record: SQSRecord):
    return {"message": record.body}

def lambda_handler(event, context):
    config.register_lambda_context(context)  # see the docs' Lambda timeouts section
    return process_partial_response(
        event=event, context=context, processor=processor, record_handler=record_handler,
    )
```

```ts
import { IdempotencyConfig, makeIdempotent } from '@aws-lambda-powertools/idempotency';
import { DynamoDBPersistenceLayer } from '@aws-lambda-powertools/idempotency/dynamodb';

const persistenceStore = new DynamoDBPersistenceLayer({ tableName: process.env.IDEMPOTENCY_TABLE! });
const config = new IdempotencyConfig({ eventKeyJmesPath: 'powertools_json(body).orderId' });

export const handler = makeIdempotent(
  async (event: APIGatewayProxyEvent, _context: Context) => { ... },
  { persistenceStore, config },
);
```

Middy users: `makeHandlerIdempotent` from `@aws-lambda-powertools/idempotency/middleware`; the
handler must return something other than `undefined`.
