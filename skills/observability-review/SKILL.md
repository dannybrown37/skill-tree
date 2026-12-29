---
name: observability-review
description: "Review what an app records about itself, and whether that explains a failure — \"review our logging\", \"are these logs useful\", \"what should we measure\", \"add tracing\", \"could we debug this in production\", \"why can't we tell what went wrong\". Picks 3 likely failures and walks each from \"a user says it broke\" to the cause, using only what is recorded. Covers structured logs and levels, request ids across calls, jobs and queues, swallowed and doubled errors, private data and secrets in telemetry, metric types and exploding labels, histograms, traces and sampling, jobs that stop silently, browser errors, cost and retention. Scales to the app: good logs and a last-run page can be enough. Returns a short ranked table: problem, file:line, why it matters, smallest fix, how to prove it. Read-only. Not how a service fails, SLOs or which alerts should exist (reliability-review), Lambda logging set-up (serverless-review), a full security pass (owasp-review), or debugging a live bug."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash
---

# Observability Review

When this app breaks, can someone find out why from what it records? Find where the answer is
"no", and the smallest change that makes it "yes". Read-only: report, don't edit, unless the user
asks for the fixes afterwards.

Rules in `references/` link the page they came from, or say *(ours)*;
[sources](references/sources.md) lists what was read and where the sources disagree. Cite those
links, never a guessed one.

## How it pairs with other skills

| | Owns |
| --- | --- |
| **observability-review** (this) | The signals: what is recorded, how, at what cost, and whether it answers a real question |
| `skill-tree:reliability-review` | How the service fails, SLOs, whether an alert should exist |
| `skill-tree:serverless-review` | Logging set-up inside Lambda (Powertools, EMF, CloudWatch alarms) |
| `skill-tree:owasp-review` | The full security pass; report a secret in a log here, once |

A missing timeout or retry you notice on the way gets one line under "Handed off", not a row.

## 1. Size the app

Read the README, deploy files and code. State the size and the evidence in one line.

| Size | Looks like | Often enough | Don't ask for |
| --- | --- | --- | --- |
| **Personal** | One process, one box, a few known users | Errors logged with cause and context, logs that survive a restart and don't fill the disk, a "last run" time for each job somewhere a person looks | Metrics server, tracing, log platform, dashboards, any vendor |
| **Team** | A few instances or services, or users who pay | All of that, plus one structured line per request, one id through every service and queue, logs in one searchable place, a few metrics on traffic, errors, latency and fullness | Tail sampling, per-team dashboards, tracing when one id in the logs answers the question |
| **Fleet** | Many services calling each other | All of that, plus traces with W3C context, sampling that keeps errors, shared names, a label budget | -- |

When two sizes fit, pick the smaller and say what would move it up. Asked to "add tracing", first
say whether an id in the logs would do. Never recommend a vendor the repo doesn't already use.

## 2. Map what is recorded

```bash
rg -n --hidden -g '!.git' "console\.(log|error|warn|info)|logger\.|logging\.|log\.(info|warn|error|debug)|print\(" .
rg -n --hidden -g '!.git' -U "catch\s*(\([^)]*\))?\s*\{\s*(\}|return|continue|break)|except[^\n]*:\s*\n?\s*(pass|continue|return)|\.catch\(\(\w*\)\s*=>" .
rg -n --hidden -g '!.git' -i "Counter|Gauge|Histogram|Summary|labelNames|labels\(|opentelemetry|traceparent|request.?id|correlation" .
rg -n --hidden -g '!.git' -i "cron|schedule|setInterval|OnCalendar|queue|worker|max-size|retention|logrotate|journald|onerror|unhandledrejection" .
```

Without `rg`, use the Grep tool or `grep -rnE`. Then check the manifest and start-up code: a
logging library, framework or proxy may already add the id, the timing or the redaction.
Note where each signal **ends up**: a file, stdout, a table, a platform. Who can read it?

**Always answer: what limits the log's size, and how many days does it hold?** Read the compose file,
unit file or log config. Docker's default driver
[never rotates](https://docs.docker.com/engine/logging/configure/), so a compose file with no
`logging:` setting is a finding at any size, unless the host's own config is in the repo.

## 3. Walk three failures

This is the heart of the review; do it before looking for anything else.

Pick the 3 failures **most likely in this app** and make them differ: one a user sees at once (a
dependency errors), one that is quiet (a job stops, a message is lost), one that is partial (slow,
or wrong for some users only). Use the app's real parts, not textbook outages.

For each, start from what a person would really say, with only what they'd know: a rough time,
perhaps a name. Then follow the code, step by step:

1. **Find it.** Which record matches this user and time? What would you search for?
2. **Follow it.** From there to the next service, job or queue: which shared id joins the two?
3. **Explain it.** Does the last record name the cause, or only say that something failed?
4. **Size it.** Can you tell if it hit one user or everyone, and since when?

Only what the code **really writes** counts: read the call that writes it, with its level and
format. If the default level drops a line, it isn't recorded. The trail ends at the first step
where a person would have to guess, reproduce it, or add logging and wait. That is a finding.

## 4. Check the rest

Open the reference for each area the app has:

| Ask | Reference |
| --- | --- |
| Can a line be searched, trusted and understood? Is each error logged once, with its cause? | [logs](references/logs.md) |
| Can one request be followed through every call, job and queue? Is a trace worth it? | [ids-and-traces](references/ids-and-traces.md) |
| Right type, unit and labels? Could the labels explode? Does an average hide the slow ones? | [metrics](references/metrics.md) |
| What stops without a sound: jobs, workers, the browser? | [silent-failures](references/silent-failures.md) |
| What private data or secrets are stored? What does it cost, and when is it deleted? | [privacy-and-cost](references/privacy-and-cost.md) |

## 5. Try to break each finding

- **Look for what already covers it**: a wrapper, a framework default, an outer handler that logs
  the rethrown error, a redaction list, a proxy log. Check the installed version. If covered, drop it.
- **Quote the line.** For something absent, name where it would live and the search that came back
  empty. Things outside the repo (log platform, uptime monitor, dashboards) are **"not seen in the
  repo"**: put them in Questions.
- **Name the question it leaves unanswered**, or the harm it does (a leak, a bill, a full disk).
  "Not structured" or "no metrics" alone is not a finding.
- **A silent catch can be right**: a best-effort cache write, a cancelled request, an expected
  "not found". Drop it if nobody would ever need to know.
- **Pick the smallest fix.** A field on an existing line beats a new line, which beats a new
  metric, which beats a new tool. If the fix adds data, check it adds no private data.

## 6. Report

Start with size, evidence and the first fix. Then the three walks, then one table of at most
**8 rows**, worst first. Use this shape even when the question is conversational.

```markdown
**Size:** Team (2 services and a queue, paying customers). **Fix first:** #1.

**Walks**
1. "My export never arrived" → `api.py:40` logs the request id → queued without it → ✗ **ends at the
   queue**: `worker.py:22` logs "export failed", with no id and no error (#1)
2. "Checkout was slow around noon" → request line has route and time → names the slow call → ✓ **cause found**

| # | Sev | Problem | Where | Why it matters | Smallest fix | How to prove it |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | high | The worker logs that an export failed, but not which one or why | `worker.py:22` `log.error("export failed")` | Nobody can tell which customer to help ([why](https://aws.amazon.com/builders-library/instrumenting-distributed-systems-for-operational-visibility/)) | Put `request_id` in the message, and call `log.exception("export failed", extra={...})` | Queue an export with a bad path: one line holds the id and the stack trace |
```

- **high**: a secret or sensitive personal data is being stored, telemetry can take the app down,
  or a likely failure that hurts users leaves no trace.
- **medium**: the cause can be found, but only by guessing, reproducing or matching times by hand.
- **low**: hygiene. Leave it out if the table is full.
- Never repeat a secret or personal value you find; name the field and the line. If a real secret
  has been logged, the fix includes changing it and clearing the stored copies.
- **How to prove it** is one thing to run on a test copy, with the line that should appear. Never
  run it against a live system during the review.

Then one line each, only where there is something to say:

- **Log limit**: the size and days it holds, or the row number that fixes it.
- **Already good**: what you checked and found handled, with `file:line`.
- **Questions**: what the repo can't show ("who can read the log platform?").
- **Not worth it at this size**: what you left out on purpose, and why.
- **Handed off**: what belongs to another skill.

If all three trails reach the cause and nothing leaks, say **"nothing worth fixing"** and show the
walks as the evidence. If only low rows are left, open with "nothing serious". Don't fill the table.
