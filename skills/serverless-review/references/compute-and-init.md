# Init code, cold starts, timeouts and concurrency

Sources:
[Lambda best practices](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html) ·
[execution environment lifecycle](https://docs.aws.amazon.com/lambda/latest/dg/lambda-runtime-environment.html) ·
[SnapStart](https://docs.aws.amazon.com/lambda/latest/dg/snapstart.html) ·
[SnapStart uniqueness](https://docs.aws.amazon.com/lambda/latest/dg/snapstart-uniqueness.html) ·
[timeout](https://docs.aws.amazon.com/lambda/latest/dg/configuration-timeout.html) ·
[concurrency](https://docs.aws.amazon.com/lambda/latest/dg/lambda-concurrency.html) ·
Lens: [Performance › AWS Lambda](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/aws-lambda-2.html),
[Reliability › Foundations (REL 1)](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/rel-foundations.html).

## What the docs say

- "Initialize SDK clients and database connections outside of the function handler, and cache
  static assets locally in the `/tmp` directory." Reused environments skip init.
- Init is limited to 10 seconds (up to 15 minutes for provisioned concurrency and SnapStart).
  Cold starts "typically occur in under 1% of invocations", from under 100 ms to over 1 s.
- Don't keep user data or anything security-sensitive in the execution environment between
  invocations: environments are reused across callers.
- Timeout: default 3 s, max 900 s. The Lens: set it "a few seconds higher than the average
  execution"; much higher means a malfunction runs long and burns concurrency, equal to one run
  means transient blips kill it. Load test to pick it.
- Account concurrency defaults to 1,000 per Region. Reserved concurrency is both a floor and a
  ceiling for one function; provisioned concurrency is pre-initialized environments (no cold
  start, extra cost) and can't exceed reserved.
- SnapStart: Java 11+, Python 3.12+, .NET 8+ (not Node.js). Snapshots are taken after init,
  so anything unique created at init (random seeds, UUIDs, temp credentials, timestamps,
  connections) is shared by every restored environment.

## Read for

- **Per-invoke setup.** Clients, DB connections, config/secret fetches, model loads inside the
  handler (checker: `CLIENT-IN-HANDLER`). Also the reverse: a module-scope connection never
  re-validated, which Lambda purges when idle ("reuse of an idle connection fails with a
  connection error"). Relational DBs: RDS Proxy (Lens).
- **Heavy imports on the cold path.** A whole web framework or SDK v2 (`aws-sdk`) bundled for
  one route; the Lens prefers API Gateway routing over in-function frameworks.
- **SnapStart uniqueness.** With `SnapStart: ApplyOn: PublishedVersions`, look for
  `uuid4()`/`random` seeds/`time.time()` at module scope. Python needs `random.SystemRandom`
  or generation inside the handler.
- **Timeout vs caller.** The timeout page warns that synchronous callers can stop waiting
  before the function times out: check the caller's own limit (API Gateway integration
  timeout, an SDK client's read timeout) is above the function's, or the caller fails while
  the function keeps running. SQS consumers: see `event-sources-and-batching.md`.
- **Concurrency guards.** A function calling a fragile downstream (RDS without a proxy, a
  rate-limited partner API) with no `ReservedConcurrentExecutions`. The Lens lists this and
  "protecting against recursive invocations" as the reasons to set it.
- **Memory.** Default 128 MB on a CPU-heavy function: "Lambda allocates CPU power in
  proportion to the amount of memory configured" (one vCPU at 1,769 MB,
  [memory page](https://docs.aws.amazon.com/lambda/latest/dg/configuration-memory.html)).
  Suggest AWS Lambda Power Tuning; don't guess a number.

## Bad / good

```python
# bad: a client and a secret fetch on every invoke
def handler(event, context):
    ddb = boto3.resource("dynamodb")
    key = boto3.client("secretsmanager").get_secret_value(SecretId=ARN)["SecretString"]
    ...

# good: init once; Powertools parameters caches the secret between invokes
from aws_lambda_powertools.utilities import parameters
TABLE = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])

def handler(event, context):
    key = parameters.get_secret(os.environ["API_KEY_SECRET"])
    ...
```

```ts
// bad
export const handler = async (event: APIGatewayProxyEvent) => {
  const client = new DynamoDBClient({});
  ...
};

// good
const client = DynamoDBDocumentClient.from(new DynamoDBClient({}));
export const handler = async (event: APIGatewayProxyEvent) => { ... };
```

## IaC to check

| | SAM / CFN | CDK | Terraform |
| --- | --- | --- | --- |
| Timeout | `Timeout:` (or `Globals.Function.Timeout`) | `timeout: Duration.seconds(n)` | `timeout = n` |
| Memory | `MemorySize:` | `memorySize:` | `memory_size =` |
| Reserved | `ReservedConcurrentExecutions:` | `reservedConcurrentExecutions:` | `reserved_concurrent_executions =` |
| SnapStart | `SnapStart: { ApplyOn: PublishedVersions }` | `snapStart` prop | `snap_start` block |
