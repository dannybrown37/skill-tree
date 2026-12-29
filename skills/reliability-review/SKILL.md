---
name: reliability-review
description: "Review a service, app or design for how it fails — \"what happens when this API is down\", \"is this ready for production\", \"reliability review\", \"are our retries safe\", \"could this cause a retry storm\", \"would we know if it broke\", \"can we restore this backup\". Covers timeouts, retries with backoff and jitter, idempotency, overload and load shedding, cascading failure, graceful degradation, health checks, SLOs and useful alerts, safe rollout and rollback, and backup plus restore, from Google's SRE books, the Amazon Builders' Library and the AWS Reliability Pillar. Scales the advice to the app, from one person's box to a fleet. Returns a short ranked table: how it fails, where, what the user sees, smallest fix, how to prove it. Read-only. Not Lambda event sources, SQS batching or DLQ wiring (serverless-review), security (owasp-review), whether logs, metrics and traces can explain a failure (observability-review), a live bug (debug it), or writing up a past outage (postmortem)."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash
---

# Reliability Review

Find the ways this service will hurt its users when something it depends on goes wrong, and
the smallest change that stops each one. Read-only: report, don't edit, unless the user asks
for the fixes afterwards.

Every rule in `references/` links the page it came from; [sources](references/sources.md)
lists what was read. Cite those links, never a guessed one.

## How it pairs with other skills

| | Covers | Use it for |
| --- | --- | --- |
| **reliability-review** (this) | How any service or design fails and recovers | Servers, workers, cron jobs, apps on one box, designs |
| `skill-tree:observability-review` | What is recorded, and whether it explains a failure | Log content, request ids, metric labels, traces |
| `skill-tree:serverless-review` | Lambda runtime and IaC wiring | Visibility timeouts, partial batches, DLQs, async invokes |
| `skill-tree:owasp-review` | App security | Injection, access control, secrets |
| `skill-tree:dynamodb-migrations` | Changing a live table | Backfill order, streams |

In a Lambda app, review the outbound calls, dependencies, alerts, rollback and backups here,
and hand the event-source wiring to serverless-review in one line.

## 1. Size the app first

The right fix depends on who is hurt and who gets woken up. Read the README, deploy files and
code, then state the size and the evidence for it in one line.

| Size | Looks like | Hold it to | Don't ask for |
| --- | --- | --- | --- |
| **Personal** | One process, one box, a few known users | Timeouts; no duplicate money or messages; off-box backup that has been restored; one outside check that says "down"; a way back to the last version | SLO documents, burn-rate alerts, canaries, circuit breakers, multi-zone, load-shedding tiers |
| **Team** | A few instances, or users who pay or depend on it | All of that, plus bounded retries with jitter, concurrency limits, local-only health checks, one or two SLOs, staged rollout | Multi-region, per-client quotas, criticality classes |
| **Fleet** | Many services or teams calling each other | All of that, plus retry budgets, deadline propagation, load shedding tested past the breaking point, burn-rate alerts, canaries | -- |

Reliability is bought with money and simplicity: AWS says
["the goal is not to make a workload as available as technically possible"](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-understanding-tradeoffs.html).
Advice from a bigger size is a finding only if the code shows the need. When two sizes fit,
pick the smaller and say what would move it up.

## 2. Map what it depends on

List before judging; most findings are a gap in this map.

```bash
rg -n --hidden -g '!.git' "fetch\(|axios|got\(|requests\.|httpx|aiohttp|urlopen|http\.Client" .
rg -n --hidden -g '!.git' -i "new (Pool|Database|Redis)|ConnectionPool|createClient|create_engine|connect\(|boto3|aws-sdk|redis|smtp" .
rg -n --hidden -g '!.git' -i "retry|backoff|attempt|setTimeout|setInterval|cron|schedule|queue" .
rg -n --hidden -g '!.git' -i "health|ready|alive|alert|sentry|backup|restore|dump|rollback|migrat" .
```

`--hidden` matters: CI workflows often hold the backup, the deploy and the cron jobs. Check the
dependency manifest too, for clients these patterns don't know.

- **Calls out**: each database, API, queue, disk. For each: the timeout, who retries, and
  whether the user can do without it (soft) or not (hard).
- **Writes**: each one that charges, sends, creates or increments. What if it runs twice?
- **Data**: each store. Can it be rebuilt from somewhere else? If not, where is the copy?
- **Change**: how a version goes out, and how it comes back.

For a **design or plan** with no code, walk the same map over the document. "Where" is the
heading or line, and something the document leaves out is a finding only if the answer
changes the design.

## 3. Walk the failures

Open the reference for each area the map touches:

| Ask | Reference |
| --- | --- |
| A dependency hangs or errors. What waits, what retries, what happens twice? | [calls-and-retries](references/calls-and-retries.md) |
| Load doubles, or half the capacity goes. What falls over first, and does it come back? | [overload-and-degradation](references/overload-and-degradation.md) |
| It is broken now. Who finds out, how, and how soon? | [monitoring-and-slos](references/monitoring-and-slos.md) |
| The new version is bad. How many users get it, and how do you go back? | [rollout-and-rollback](references/rollout-and-rollback.md) |
| The disk is gone, or a bug deleted rows last week. What do you restore, and has anyone? | [backup-and-restore](references/backup-and-restore.md) |

Follow one request and one scheduled job all the way through. Three combinations matter more
than any single missing setting:

1. **No timeout + shared pool**: one slow dependency takes down pages that never use it.
2. **Retry + not idempotent**: the timeout fires, the work had finished, and it runs again.
3. **Failure caught and hidden**: the error is swallowed, so a job stays dead for weeks.

## 4. Check each finding before it goes in

- **Open the code.** A wrapper, a library default, or a proxy may already set the timeout or
  do the retry; look at the installed version. Drop the finding if so.
- **Quote the line.** For something absent, name where it would live and the search that came
  back empty. Infrastructure outside the repo (uptime monitor, disk snapshots, dashboards) is
  **"not seen in the repo"**, not "missing": put it in Questions unless the repo shows it isn't
  there.
- **Say what triggers it.** No believable trigger at this size, no row.
- **Pick the smallest fix.** A timeout argument beats a circuit breaker; a unique index beats
  an idempotency service. A fix that adds a fallback path needs a reason: see
  [degradation](references/overload-and-degradation.md#degrade-dont-fall-back).

## 5. Report

Start with one line: size, evidence, and the failure to fix first. Then one table, at most
**10 rows**, ranked by harm × how likely, worst first. Use the table even when the question is
conversational.

```markdown
**Size:** Team (3 instances behind nginx, paying customers). **Fix first:** #1.

| # | Sev | How it fails | Where (evidence) | What the user sees | Smallest fix | How to prove it |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | high | Payment API hangs; the call never gives up and all 8 workers end up waiting | `src/pay.py:31` `requests.post(url, json=body)` has no `timeout` | Every page hangs, not just checkout | `timeout=(3.05, 10)` ([why](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp05.html)) | Point `PAY_URL` at a socket that accepts and never answers; `/` still loads |
```

- **high**: loses or duplicates data or money, or one fault takes the whole service down.
- **medium**: an outage lasts longer, spreads further, or goes unseen.
- **low**: hygiene. Leave it out if the table is full.
- **How it fails** is a chain of events (trigger → what breaks), not the name of a missing
  pattern. **What the user sees** is in the user's words.
- **How to prove it** is one thing someone can run, with the result that shows the fix works.
  Never run it against a live system during the review.

Then, one line each, only where there is something to say:

- **Already solid**: what you checked and found handled, with `file:line`.
- **Questions**: facts the repo can't show ("is the volume snapshotted?").
- **Not worth it at this size**: the well-known patterns you left out on purpose, and why.
- **Handed off**: what belongs to another skill.

A sound service gets a short report. Say "no high findings" plainly and don't fill the table.
