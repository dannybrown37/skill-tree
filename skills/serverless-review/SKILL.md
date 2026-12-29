---
name: serverless-review
description: "Review AWS Lambda serverless code and its IaC — \"review this Lambda\", \"is this SQS consumer safe\", \"check our SAM/CDK/Terraform for Lambda problems\", \"why is this function retrying forever\", \"serverless review\". Python and TypeScript handlers with SAM, CDK or Terraform. Checks init code and cold starts, batching and partial batch responses, timeouts vs visibility timeouts, retries, DLQs and on-failure destinations, idempotency, recursion, least-privilege IAM, secrets and structured logging, against the AWS Well-Architected Serverless Lens and the Lambda developer guide. Reports severity, file:line, fix and an AWS doc link. Read-only. Not table design (dynamodb-modeling), an OWASP pass (owasp-review), how a service outside Lambda fails, backups and rollout (reliability-review), or logs, metrics and traces outside Lambda (observability-review)."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash
---

# Serverless Review

Find what breaks, duplicates, loops or over-grants in an AWS Lambda service, in the handler
code and in the IaC that wires it. Report each finding with severity, file:line, a concrete fix
and the AWS doc that backs it. Read-only: report, don't edit, unless the user asks for the
fixes afterwards.

Grounded in the
[Well-Architected Serverless Applications Lens](https://docs.aws.amazon.com/wellarchitected/latest/serverless-applications-lens/welcome.html),
the [Lambda developer guide](https://docs.aws.amazon.com/lambda/latest/dg/best-practices.html),
Powertools for AWS Lambda ([Python](https://docs.aws.amazon.com/powertools/python/latest/),
[TypeScript](https://docs.aws.amazon.com/powertools/typescript/latest/)) and [IAM least-privilege guidance](https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html#grant-least-privilege).

## How it pairs with other skills

| | Covers | Use it for |
| --- | --- | --- |
| **serverless-review** (this) | Lambda runtime behaviour + IaC wiring | Retries, batching, timeouts, init, recursion, IAM scope |
| `skill-tree:owasp-review` | OWASP Top 10:2025, incl. IDOR, injection, authn | App-security findings in the same handlers |
| `skill-tree:dynamodb-modeling` | Keys, GSIs, access patterns | A table the functions read or write |
| `skill-tree:dynamodb-migrations` | Changing a live table (GSI backfill, streams) | A diff that alters a table Lambda consumes via streams |

Don't redo their work here: when the diff touches a table's keys or indexes, say "table design:
run dynamodb-modeling" and move on; when you see an injection or IDOR, file it once and point
at owasp-review for the full security pass. Overlap is expected on IAM wildcards and secrets in
env vars; report them once.

## 1. Pick the scope

- **Diff** (default when the branch has changes): `git diff --name-only --diff-filter=d
  <base>...HEAD`, where `<base>` is the upstream or `origin/main`. Review changed lines, but
  open the IaC that wires a changed handler (and the handler a changed template points at):
  most findings here are a mismatch between the two.
- **Repo**: the user says "whole repo", or there's no diff. Start from the IaC (`template.yaml`,
  `*.tf`, the CDK stack), list every function and its triggers, then read each handler.

## 2. Run the checker

```bash
skill-tree serverless-review .                          # a repo (honours .gitignore)
git diff --name-only --diff-filter=d origin/main... | xargs -r skill-tree serverless-review
skill-tree serverless-review . --json                   # same findings, machine-readable
skill-tree serverless-review cdk.out/                   # synthesized CDK templates (skipped by default)
```

**Claude:** on a whole repo, delegate the run to the `checker-summarizer` subagent and ask it
to keep each hit's rule, file:line and severity. **No subagents:** run it yourself.
Either way, run it as its own command: chained with `cat`, long output is cut and hits vanish.

If `skill-tree` isn't on `PATH`:
`"${CLAUDE_PLUGIN_ROOT:-${SKILL_TREE_DIR:-$HOME/projects/skill-tree}}/skills/serverless-review/scripts/serverless-review"`.

Exit `0` = no hits, `1` = hits, `2` = a path doesn't exist or nothing scannable. Each hit has a
rule id, pillar, severity, file:line, the line (secret values masked), `fix:` and AWS `ref:`.

What it sees (stdlib only, no YAML/HCL parser, so formatted templates only):

| Rule | Looks at |
| --- | --- |
| `CLIENT-IN-HANDLER` | `boto3.client`/`new XClient()`/DB connect inside a handler body |
| `PRINT-LOGGING` | `print` / `console.log` in a handler file |
| `S3-RECURSION` | handler writes to `event…s3.bucket.name`; IaC grants write on the trigger bucket |
| `ESM-NO-PARTIAL-BATCH` | SQS/Kinesis/DynamoDB mapping without `ReportBatchItemFailures` |
| `STREAM-NO-FAILURE-DEST` | stream mapping with no on-failure destination or retry cap |
| `SQS-NO-DLQ` | source queue without a redrive policy |
| `TIMEOUT-GE-VISIBILITY` / `VISIBILITY-UNDER-6X` | function timeout vs its queue's visibility timeout |
| `ASYNC-NO-FAILURE-DEST` | S3/SNS/EventBridge-triggered function with no DLQ or on-failure destination |
| `IAM-WILDCARD-ACTION` / `-SERVICE-WILDCARD` / `-WILDCARD-RESOURCE` / `-FULL-ACCESS` / `-SHARED-ROLE` | IAM scope |
| `SECRET-ENV-LITERAL` / `SECRET-ENV-PLAINTEXT` | secret-named Lambda env vars, literal or resolved |

Not seen by the checker, so read for them: async invokes made from code
(`InvocationType="Event"`), loops through the function's own SQS queue, SNS topic or DynamoDB
stream (only the S3 loop is checked), and resources defined in another stack.

Pass a whole directory for Terraform: resources are matched across the `.tf` files in one
directory, so a diff-only file list can miss a queue defined in an untouched file.

Hits are **leads, not verdicts**. Open each and confirm it: a client built in a handler that
runs once per container behind a cache, a wildcard on `xray:PutTraceSegments` (which only takes
`*`), or an S3 write to a prefix the trigger filter excludes are false positives -- drop them
and say why in one line. A line can opt out with `serverless-review: ignore` in a comment;
treat existing ignores as claims to check.

## 3. Read for what grep can't see

The checker covers the greppable half. The highs are often in the reading. Open the
reference for each area the code touches:

| Area | Reference | Read especially for |
| --- | --- | --- |
| Init, cold starts, concurrency | [compute-and-init](references/compute-and-init.md) | per-invoke setup, SnapStart uniqueness, timeouts vs callers, reserved concurrency |
| Event sources and batching | [event-sources-and-batching](references/event-sources-and-batching.md) | partial batch responses done right, FIFO ordering, visibility math, stream poison pills |
| Async invokes, retries, failure | [async-and-failures](references/async-and-failures.md) | DLQ vs destinations, retry counts, recursion loops |
| Idempotency | [idempotency](references/idempotency.md) | at-least-once delivery with non-idempotent side effects (charges, emails, counters) |
| IAM and secrets | [iam-and-secrets](references/iam-and-secrets.md) | shared roles, scope, secrets fetched at runtime |
| Logging and observability | [observability](references/observability.md) | structured logs, correlation ids, logged events/PII, alarms |

The one reading check that matters most: **every event-source-mapped or async-invoked handler
runs at least once, not exactly once.** If it charges a card, sends an email, increments a
counter or calls a non-idempotent API without an idempotency key, that's a high.

## 4. Severity

- **high**: loses or duplicates data or money, loops, or exposes credentials: non-idempotent
  side effect on an at-least-once trigger, timeout ≥ visibility timeout, recursive S3 write,
  `Action: "*"`, a literal secret in env, a batch handler that swallows failures so records
  are deleted unprocessed.
- **medium**: degrades under failure or load, or widens the blast radius: no partial batch
  response, no DLQ / on-failure destination, unbounded stream retries, client per invoke,
  service-wide IAM wildcards, secrets resolved into env.
- **low**: hygiene: `print` logging, visibility under 6x, shared role, missing alarms.

Raise or lower the checker's default when context says so (a client in a handler that runs
once a day is low; `ESM-NO-PARTIAL-BATCH` on a FIFO queue whose handler already stops at the
first failure and raises is still medium) and say why.

## 5. Report

Use the table below even when the request is conversational ("what will bite us"): a short
lead sentence is fine, but every finding, including absent things like "no alarms", gets its
own row with its own Sev and Where, not a section heading for severity or a prose bullet after
the tables. One IAM statement with `Action: "*"` and `Resource: "*"` is one grant: one row at
the highest severity, naming both, fixed with the specific actions on the specific ARN. Group
by pillar (Security, Reliability, Performance efficiency, Operational excellence), highest
severity first. **Where** is the repo-relative `file:line` (`src/worker.py:23`, not
`worker.py:23`); for something absent (no DLQ, no alarm) use the resource's line in the
template. **Ref** is the AWS doc URL the checker or the reference gives -- never a guessed one:

```markdown
### Reliability
| Sev | Where | Issue | Fix | Ref |
| --- | --- | --- | --- | --- |
| high | `template.yaml:12` | Worker timeout 60s ≥ Jobs visibility 60s: messages redeliver mid-run | VisibilityTimeout ≥ 360 (6x), raise the queue first | https://docs.aws.amazon.com/lambda/latest/dg/services-sqs-configure.html |
```

Then, briefly:

- **Dropped leads**: checker hits judged false positives, one line each with the reason.
- **Handed off**: table design → dynamodb-modeling, live-table change → dynamodb-migrations,
  app-security → owasp-review, with the file that prompted it.
- **Not checked**: areas you didn't cover and why (e.g. "Kafka mappings: none in this repo").
- A clean result is a valid result. Say "no high findings" plainly; don't pad with generic
  advice.
