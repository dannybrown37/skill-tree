# Silent failures: jobs, workers, browsers

Sources: Prometheus, [instrumentation](https://prometheus.io/docs/practices/instrumentation/) and
[when to use the Pushgateway](https://prometheus.io/docs/practices/pushing/) ·
[OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) ·
MDN: [`error`](https://developer.mozilla.org/en-US/docs/Web/API/Window/error_event),
[`unhandledrejection`](https://developer.mozilla.org/en-US/docs/Web/API/Window/unhandledrejection_event),
[`sendBeacon`](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon) ·
React, [`createRoot`](https://react.dev/reference/react-dom/client/createRoot).

## Work that stops without a sound

A job that never starts writes no error. Searching for errors finds nothing, and that looks healthy.

- **Record success, not only failure.** The key number for a job is
  [the last time it succeeded](https://prometheus.io/docs/practices/instrumentation/#batch-jobs).
- **Write it last**, after the work is done and only if it worked. A "started" line, or a time
  written in a `finally`, proves nothing.
- **Say how much was done.** "Succeeded, 0 records" for a week is a failure. Record items seen,
  done, skipped and failed.
- **A long-running loop or worker** needs [the time it last processed something](https://prometheus.io/docs/practices/instrumentation/#offline-processing).
  If quiet periods are normal, a test item sent through the whole path tells "idle" from "stuck".
- **A failure must reach the exit code.** `job || true`, a pipe without `pipefail`, or a caught
  error followed by exit 0 tells the scheduler all is well *(ours)*.
- **Where does cron output go?** `>/dev/null 2>&1` throws the only evidence away *(ours)*.

**Smallest version, for one box** *(ours)*: a table with one row per job, shown on a page someone
already opens. Mark a job late when it is older than its schedule plus some slack.

```sql
CREATE TABLE job_runs (job TEXT PRIMARY KEY, last_ok_at TEXT, items INTEGER, last_error TEXT, last_error_at TEXT);
```

The page must work out "late" from the time, not trust a stored "ok". If the page and the jobs live
on the same box, neither shows that the box is down: hand that to reliability-review, with the
question of who gets alerted.

With Prometheus, a job for a whole service can push to the
[Pushgateway, close to its only valid use](https://prometheus.io/docs/practices/pushing/). It keeps
old values forever, so look at the timestamp, not at whether the metric exists.

## Errors in the browser

The server log shows 200s while the page is blank. Ask: if the main button threw an error for every
user, what would be recorded?

- **Two handlers, not one.** `error` covers errors thrown directly;
  [a rejected promise fires `unhandledrejection` instead](https://developer.mozilla.org/en-US/docs/Web/API/Window/error_event),
  and that includes any uncaught error in an `async` function.
- **Frameworks catch first.** In React, use `onUncaughtError` and `onCaughtError` on
  [`createRoot`](https://react.dev/reference/react-dom/client/createRoot#error-logging-in-production);
  an error boundary that only shows "Something went wrong" records nothing.
- **Failed calls**: a `fetch` that gets a 500 does not throw. Look for a missing `res.ok` check.
- **Send**: message, stack, app version, route template, request id of the failed call. **Not**: form
  values, the full URL with its query, tokens
  ([OWASP](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#data-to-exclude)).
- **Deliver**: [`sendBeacon`](https://developer.mozilla.org/en-US/docs/Web/API/Navigator/sendBeacon)
  survives leaving the page, up to 64 KiB. Limit how many one page may send *(ours)*.
- **The endpoint takes input from anyone.** Limit size and rate, and
  [treat what arrives as untrusted](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html#event-data-sources).
- **Minified stacks** need source maps kept for each version, not necessarily public *(ours)*.

One small `/client-errors` route that writes to the normal log is enough for most small apps. OTel
calls its own browser support
[experimental and mostly unspecified](https://opentelemetry.io/docs/languages/js/getting-started/browser/).

## Prove it

- Turn the schedule off on a test copy: the page shows the job as late.
- Throw from a click handler and from an `async` one: both reach the server log.
