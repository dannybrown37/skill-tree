# Private data, cost, and how long to keep it

Sources: [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) ·
OpenTelemetry (OTel): [handling sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/),
[HTTP spans](https://opentelemetry.io/docs/specs/semconv/http/http-spans/) ·
[Builders' Library](https://aws.amazon.com/builders-library/instrumenting-distributed-systems-for-operational-visibility/) ("ABL") ·
[Docker logging](https://docs.docker.com/engine/logging/configure/) ·
[journald.conf](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html).

## What must not be stored

OWASP's [data to exclude](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude):
passwords, access tokens, session ids, keys, connection strings, card and bank data, health data and
government ids. Names, email addresses and phone numbers need care too.

It rarely looks like `log(password)`. Read for:

| Line | Leaks |
| --- | --- |
| `log.info("request", headers)`, `log(req)` | `Authorization`, cookies |
| `log(req.body)`, "for debugging" | Passwords, card data, private messages |
| `log(url)`, a proxy log, `url.full` on a span | Reset links, signed URLs, `?token=` |
| `log(user)`, `log(error.config)`, `log(settings)` | Password hash, API key in the client's headers, all secrets |
| Error messages from a parser or database | The bad value itself. OTel warns that [`exception.message` may be sensitive](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/#attributes) |
| Metric labels, span attributes, baggage, session replay | The same, in a place nobody checks |

- **Choose what to log, don't list what to hide.** ABL uses opt-in, so a field added next year isn't
  logged by accident. A block list is second best.
- **Log an internal id, not the email.** Support still needs to
  [find the user](https://aws.amazon.com/builders-library/instrumenting-distributed-systems-for-operational-visibility/),
  so removing every identifier is not the fix.
- **Hashing an id is weak**: short or guessable values
  [can be worked back](https://opentelemetry.io/docs/security/handling-sensitive-data/#replacing-userid-with-userhash).
- **Check the library's defaults.** OTel asks instrumentation to redact
  [a short list of signed-URL keys](https://opentelemetry.io/docs/specs/semconv/http/http-spans/).
  Your own `?token=` isn't on it.
- **Already logged?** Change the secret, then clear the stored copies, archives included *(ours)*.

Who can read the logs? OWASP and ABL both ask for limited access. Sending telemetry to another
company is sharing the data with them.

## Size, and how long to keep it

- **Will it fill the disk?** Docker's default `json-file` driver
  [never rotates](https://docs.docker.com/engine/logging/configure/); set `max-size` and `max-file`,
  or use the `local` driver. journald
  [caps itself](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html) at 10% of
  the disk, at most 4G. A file the app opens itself needs rotation. If the database shares the disk,
  a full log stops the app.
- **Does it last long enough?** Work out how many days the cap really holds. It must be longer than
  the time it takes someone to complain *(ours)*. Also check that logs survive a restart and a
  deploy: a container's log goes when the container is removed.
- **Is anything dropped?** journald drops messages from a service that writes
  [more than 10,000 in 30 seconds](https://www.freedesktop.org/software/systemd/man/latest/journald.conf.html)
  by default, which is just when an error loop starts.
- **Is it deleted on time?** OWASP: not before the required period ends, and
  [not kept beyond it](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#disposal-of-logs).
  A platform set to "never expire" costs more each month and keeps personal data for good.

| Kind | Starting point *(ours; law or contract wins)* |
| --- | --- |
| Request and error logs | 30 days |
| Debug detail | Days |
| Metrics | A year, so seasons can be compared |
| Traces | A week or two |

**Cut cost in this order** *(ours)*: delete lines nobody reads; drop labels; shorten retention;
sample successful requests, never errors. State the cost only from numbers you have (lines per
request × size × traffic). Otherwise ask.

## Prove it

Put a marker such as `SECRET-CANARY-1` in a password field, a token header and a query string on a
test copy. Then search every log, metric and trace for it: nothing found.
