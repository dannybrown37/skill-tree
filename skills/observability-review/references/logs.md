# Logs

Sources: [Builders' Library, instrumenting distributed systems](https://aws.amazon.com/builders-library/instrumenting-distributed-systems-for-operational-visibility/)
("ABL" below) ·
[OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) ·
OpenTelemetry (OTel): [log data model](https://opentelemetry.io/docs/specs/otel/logs/data-model/),
[events](https://opentelemetry.io/docs/specs/semconv/general/events/),
[recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/),
[exceptions in logs](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/).

## One line per unit of work

One request, one message or one job run gives **one** summary line with everything about it: who,
what, result, how long, and the time and result of each dependency call (ABL). A failed request is
then one line to find, not twenty to join.

- **Written even when it is refused.** Capture the details before validation, login or throttling
  can reject the request (ABL). Write the line in a `finally` or a response hook *(ours)*.
- **Work that takes minutes** also logs progress now and then, so you can see where it is (ABL).
- **When, where, who and what** on each line (OWASP). Include the app version *(ours: "did it start
  with the deploy?" is the first question)*.

## Names and shape

- **Stable event names, changing values in fields.** An event name
  [must not include dynamic values](https://opentelemetry.io/docs/specs/semconv/general/events/).
  `f"export {id} failed for {n} rows"` can't be counted; `export_failed` with `export_id` and `rows` can.
- **One name for one thing.** `userId`, `user_id` and `uid` in three files means three searches.
- **Structured output (JSON)** once anything but a person reads it. It also stops forged lines: user
  input with a line break can fake an entry in plain text (OWASP, log injection). Limit the length
  of user input too.
- On one box, read by one person, plain text with a time, a level and `key=value` is fine *(ours)*.

## Levels

| Level | Means | Example |
| --- | --- | --- |
| ERROR | Something went wrong and nothing handled it | Request ended in a 500; a message was given up |
| WARN | Failed, but the code expects and handles it | A call timed out and the caller copes |
| INFO | Something normal happened | The one line per request |
| DEBUG | Detail, usually off | A cancelled request, payload sizes |

This follows OTel's [severity guidance](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/#severity)
(still marked "Development"). Test: if ERROR lines appear every day and nobody acts, the level is
wrong *(ours)*. Have a way to turn detail up for a while without a deploy (ABL).

## Errors: once, with cause and context

- **Once.** OTel: it's
  [not recommended to record the same exception more than once](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/#recording-exceptions).
  Log-and-rethrow at three layers looks like three failures. Log where it is **handled**; lower
  layers add context and rethrow.
- **With the cause.** Keep the type, message and stack. Wrap without losing the original:
  `raise ExportError(export_id) from err`, `new Error('export failed', { cause: err })`.
- **With context.** Which record, which dependency, which attempt, how long it waited. Also the
  request id the other service returned, so its owner can look it up (ABL).
- **Retries that worked** are not errors for the whole operation (OTel). Put the attempt count on
  the summary line *(ours)*.

Read for these:

| Looks fine | What is recorded |
| --- | --- |
| `JSON.stringify({ err })` | `{"err":{}}`: [only enumerable properties are written](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Global_Objects/JSON/stringify), and an Error's aren't. Log `err.stack`, or use the logger's error serializer |
| `log.error(f"failed: {e}")` | No stack; and empty text for errors with no message. Use [`log.exception`](https://docs.python.org/3/library/logging.html#logging.Logger.exception) |
| `catch { return [] }` | Nothing. "The API is down" now looks like "no results" |
| `if (!res.ok) throw new Error('bad response')` | Not which call, nor which status |
| `res.status(500).json({ error: 'failed' })` with no log | The user knows more than you do |

## Not too much either

- Lines nobody uses hide the ones that matter. ABL's teams tune noise by reading their own logs.
- **Limit repeats**: an error loop can write big stack traces fast. ABL limits how often one logger
  may write.
- **A logging failure must not break the app** (OWASP), and logs must not fill the disk the
  database uses. See [privacy-and-cost](privacy-and-cost.md#size-and-how-long-to-keep-it).

## Prove it

Break one dependency on a test copy and make one request. Search for its id: **one** ERROR with the
type, stack and dependency name, and one summary line.
