# Ids and traces

Sources: [W3C Trace Context](https://www.w3.org/TR/trace-context/) ·
OpenTelemetry (OTel): [context propagation](https://opentelemetry.io/docs/concepts/context-propagation/),
[messaging spans](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/),
[sampling](https://opentelemetry.io/docs/concepts/sampling/),
[baggage](https://opentelemetry.io/docs/concepts/signals/baggage/) ·
[Builders' Library](https://aws.amazon.com/builders-library/instrumenting-distributed-systems-for-operational-visibility/) ("ABL").

## One id, all the way

The front door creates an id, every log line carries it, and every call passes it on (ABL). Check
each hop; the id is usually lost at one of these:

| Hop | Check |
| --- | --- |
| Request → log lines | Set once per request, not added by hand. Node: [`AsyncLocalStorage`](https://nodejs.org/api/async_context.html). Python: [`contextvars`](https://docs.python.org/3/howto/logging-cookbook.html#use-of-contextvars) |
| Service → service | Sent as a header by the shared client, **and read** by the receiver. A sender with no reader is common |
| Service → queue → worker | Stored in the message. Producer and consumer [can't be joined unless the context travels with the message](https://opentelemetry.io/docs/specs/semconv/messaging/messaging-spans/#context-propagation) |
| Request → background work | Copied by hand into the job. ABL finds this error-prone across threads, so passes it as an argument |
| Batch of messages | Each message keeps its own id; the batch line lists or links them |
| Scheduled job | No request exists, so make an id for the run *(ours)* |
| App → user | Shown on the error page or returned in a header, so "it broke" arrives with an id *(ours)* |

Use the standard header `traceparent` (`00-<32 hex>-<16 hex>-<2 hex>`) when more than one team or
tool is involved: OTel [uses it by default](https://opentelemetry.io/docs/concepts/context-propagation/#propagation).
For two services you own, one `X-Request-Id` is enough *(ours)*.

**Edges you don't control.**

- *Incoming*: check length and format, and consider starting a new trace at the public edge. A
  caller who sets the sampled flag can
  [run up your bill or make ids collide](https://www.w3.org/TR/trace-context/#denial-of-service).
- *Outgoing*: don't send internal ids or baggage to outside services without a reason. Baggage is
  [sent on automatically](https://opentelemetry.io/docs/concepts/signals/baggage/#baggage-security-considerations),
  so it must never hold credentials.
- The id itself must hold [no personal data](https://www.w3.org/TR/trace-context/#privacy-considerations):
  not an email address, not a user number.

## Is a trace worth it?

A trace answers "**where** did the time go, across services?". One id in the logs answers "what
happened to this request?". Prefer the id until the first question keeps coming up *(ours)*.

| Situation | Enough |
| --- | --- |
| One process | Request line with the time of each dependency call |
| Two or three services | Shared id in every log |
| Many services, or calls that fan out | Traces, with the trace id in the logs too |

When there is tracing, look for:

- **Broken traces**: every service starts its own, because one hop drops the header.
- **Names with ids in them**: a span is `GET /users/:id`, not `GET /users/81723`
  ([low-cardinality names](https://opentelemetry.io/docs/specs/semconv/http/http-spans/#name)).
- **Failures shown as fine**: the span ends without error status and `error.type`
  ([recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/#recording-errors-on-spans)).

## Sampling

- **Don't sample small traffic.** OTel says sampling may not fit at
  [tens of small traces a second or fewer](https://opentelemetry.io/docs/concepts/sampling/#when-not-to-sample),
  and suggests thinking about it from 1,000 a second.
- **Head sampling** decides at the start, so it
  [can't promise to keep every trace with an error](https://opentelemetry.io/docs/concepts/sampling/#head-sampling).
  At 1%, the trace a user complains about is probably gone. Errors must still be in the logs.
- **Tail sampling** decides at the end and can keep all errors and slow requests. It needs a
  stateful service that someone has to run. Fleet only.
- **Decide once per trace** and follow the caller's flag, or you get traces with holes.
- **Never compute rates from sampled data** without the sampling rate; count before sampling *(ours)*.

## Prove it

Send one request with a known id through the longest path on a test copy, queue included. Search
every log for it: each hop appears.
