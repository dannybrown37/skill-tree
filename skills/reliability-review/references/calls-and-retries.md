# Timeouts, retries, idempotency

Sources:
[Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) ·
[Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) ·
SRE Book, [Handling Overload](https://sre.google/sre-book/handling-overload/) and
[Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) ·
AWS Reliability Pillar [REL04-BP04](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel04-bp04.html),
[REL05-BP03](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp03.html),
[REL05-BP05](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp05.html).

## Timeouts

- **Every call that leaves the process has one**, "even on the same box", and it covers both
  connecting and the request
  ([Builders' Library](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)).
  Framework defaults are
  ["often infinite or far higher than your service goals allow"](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp05.html).
- **Pick the number from the dependency's own latency.** Amazon chooses an acceptable rate of
  false timeouts (say 0.1%) and uses that percentile (p99.9), with padding when p99.9 is close
  to p50 and extra for internet latency (same article). With no metrics, a few seconds for a
  page and longer for a batch job is a fair start; say it is a guess.
- **Too low is also a failure**: normal requests time out, get retried, and add load.
- **Deadlines far above normal latency are usually bad.** In the SRE Book's example, 5% of
  requests hanging until a 100 s deadline use up every thread and turn into 80% errors
  ([bimodal latency](https://sre.google/sre-book/addressing-cascading-failures/#bimodal-latency)).
- **The inner timeout is shorter than the outer one.** If the proxy gives up at 30 s and the
  handler calls something with a 60 s timeout, the server works for nobody. Pass the time left
  down the stack instead of a fresh number
  ([deadline propagation](https://sre.google/sre-book/addressing-cascading-failures/#deadline-propagation-1)).
- **Scheduled jobs too.** A hung job with a "still running" guard never runs again.

Defaults worth knowing. Check the installed version:

| Client | Default |
| --- | --- |
| Python `requests` | [None: "requests do not time out unless a timeout value is set explicitly"](https://requests.readthedocs.io/en/latest/user/advanced/#timeouts) |
| Python `httpx` | [5 s of network inactivity](https://www.python-httpx.org/advanced/timeouts/) |
| Python `urllib.request.urlopen` | [The global socket default](https://docs.python.org/3/library/urllib.request.html#urllib.request.urlopen), which is none unless set |
| Node `fetch` (undici) | [Connect 10 s, headers 300 s, body 300 s between chunks](https://github.com/nodejs/undici/blob/main/docs/docs/api/Client.md) |
| PostgreSQL `statement_timeout` | [0, disabled](https://www.postgresql.org/docs/current/runtime-config-client.html#GUC-STATEMENT-TIMEOUT) |

## Retries

- **Retry only what a retry can fix.** Network errors, 5xx and 429 may pass; permission,
  configuration and validation errors will not
  ([REL05-BP03](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp03.html)).
- **Backoff, jitter and a cap, all three.** Backoff and jitter without a cap let backlogs grow;
  a cap without backoff still overloads the backend (same page). Google:
  ["always use randomized exponential backoff"](https://sre.google/sre-book/addressing-cascading-failures/#retires).
- **Retry at one layer.** Three retries at each of five layers is 243x load on the database
  ([Builders' Library](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)).
  Count the hidden layers: SDK, HTTP library, queue redelivery, browser, a user pressing reload.
- **Three attempts is a good ceiling.** Google's clients stop at three tries per request, and
  retry only while retries are under 10% of their traffic, which holds growth to 1.1x
  ([deciding to retry](https://sre.google/sre-book/handling-overload/)). A budget matters once
  many clients share a backend; one small app needs only the cap.
- **Failing for good is loud.** After the last try, return or raise. Don't log and carry on.
- **Jitter timers too.** Cron jobs and polling on every instance at `:00` make their own spike;
  Amazon uses a fixed offset per host so a problem repeats in a pattern (Builders' Library).

```python
# bad: retries everything, at once, in step with every other client
while True:
    try:
        return requests.post(url, json=body)
    except Exception:
        time.sleep(1)

# good: bounded, spread out, only errors that can pass; safe because of the key
for attempt in range(3):
    if attempt:
        time.sleep(random.uniform(0, 2**attempt))
    try:
        response = requests.post(url, json=body, headers={"Idempotency-Key": key}, timeout=(3.05, 5))
        if response.status_code < 500 and response.status_code != 429:
            response.raise_for_status()
            return response
    except (requests.ConnectionError, requests.Timeout):
        pass
raise PaymentUnavailable(order_id)
```

Add up the worst case: here 3 tries at about 8 s plus up to 6 s of waiting is 30 s. If the proxy
gives up before that, use shorter timeouts or fewer tries. No sleep after the last try.

Prefer the retry in the SDK or a known library to a hand-written loop (REL05-BP03).

## Idempotency

A timeout "doesn't necessarily mean that side effects haven't happened"
([Builders' Library](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)).
Anything that is retried, redelivered, double-clicked or re-run after a crash must be safe to
run twice.

- **The caller makes the key, once per intent**, and reuses it on every retry. A key made
  inside the retry loop protects nothing. Hashing the parameters is a guess: two identical
  requests can both be meant
  ([Making retries safe](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/)).
  Don't use timestamps ([REL04-BP04](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel04-bp04.html)).
- **Record the key and do the work in one transaction** (Making retries safe). "Check, then
  insert" is a race; a unique constraint is not.
- **A repeat gets the same answer**, not "already exists", and the same key with different
  parameters is an error (same article).
- **Pass the key on** to the next service (REL04-BP04). For Stripe that is
  [`Idempotency-Key`](https://docs.stripe.com/api/idempotent_requests); v1 keys can be removed
  after 24 hours, so a replay next week is a new charge.
- **Keep keys longer than the latest possible retry**, then expire them.
- **Don't add keys everywhere.** Reads, "set X to Y" updates and upserts on a natural key are
  already safe; needless idempotency is a listed anti-pattern (REL04-BP04).

```sql
-- the smallest version for one database: let the index decide
-- NOT NULL matters: a unique index lets any number of NULL keys through
ALTER TABLE charges ALTER COLUMN request_id SET NOT NULL;
CREATE UNIQUE INDEX charges_request ON charges (request_id);
INSERT INTO charges (request_id, order_id, cents) VALUES ($1, $2, $3)
ON CONFLICT (request_id) DO NOTHING
RETURNING id;  -- no row back means a repeat: read the first one and return that
```

Reject a request that has no key instead of making one up on the server.

When the side effect is outside the database (a card, an email), no transaction covers both.
Write the intent first, call with the provider's key, then mark it done; a sweep retries what
was left in between.

Lambda event sources and batch handlers: use `skill-tree:serverless-review`.

## Prove it

- Timeout: point the client at a server that accepts and never answers
  (`python3 -c "import socket,time; s=socket.create_server(('127.0.0.1',9999)); time.sleep(600)"`)
  and assert the call fails within the limit.
- Retry: a stub that fails twice then succeeds gets exactly 3 calls; a 400 gets exactly 1.
- Idempotency: send the same request twice at the same time; count one row and one charge.
