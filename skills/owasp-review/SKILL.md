---
name: owasp-review
description: "Review a diff or a repo for OWASP Top 10:2025 risks, or an API against the OWASP API Security Top 10 (2023) — \"check this against the OWASP Top 10\", \"OWASP review\", \"API security review\", \"any IDOR / BOLA / mass assignment / SSRF / injection here\", \"is this IAM policy too broad\". Reports each finding by 2025 category (or API1-API10 risk), severity and file:line with a concrete fix, mapping 2017/2021 names onto 2025. Tuned for Python (FastAPI/Flask, boto3), TypeScript/Node (Express/Hono, React) and AWS serverless (Lambda, API Gateway, DynamoDB, IAM, S3). Read-only. Reviews code and IaC that exist; a design or plan is skill-tree:threat-model, and an API's shape, status codes or breaking changes are skill-tree:api-design-review. Not the red-team pass — that's skill-tree:adversarial-review."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash
---

# OWASP Review

Find OWASP Top 10:2025 risks in a diff or a repo and report them by category, severity and
file:line, each with a concrete fix. Read-only: report, don't edit, unless the user asks for
the fixes afterwards.

Categories follow [the 2025 list](https://top10.owasp.org/2025/). Someone saying "XXE",
"insecure deserialization", "A3 sensitive data exposure" or "A10 SSRF" means a 2017/2021
name: report it under its 2025 home from [references/mapping.md](references/mapping.md).

**API mode.** When the user asks for an API security review, names an `API1`–`API10` id,
BOLA/BFLA/mass assignment, or the code in scope is an API with no UI (FastAPI/Flask/Express/
Hono routes, API Gateway + Lambda), report against the
[OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
instead: same steps, differences marked **API** below, crosswalk in
[references/api/mapping.md](references/api/mapping.md). Unsure which list? Use 2025.

## How it pairs with other reviews

| | Finds | Method |
| --- | --- | --- |
| **owasp-review** (this) | Coverage of all ten categories, incl. IaC/IAM and supply chain | Checker leads + reading, mapped to OWASP |
| `/security-review` (Claude built-in) | Exploitable vulns in the pending diff | General review, no OWASP map or IaC checklist |
| `skill-tree:threat-model` | Risky flows and trust decisions in a design or plan | Data-flow diagram + STRIDE/LINDDUN; no line-level findings |
| `skill-tree:adversarial-review` | Proof that a specific finding breaks | Constructs and runs a failing input; manual, expensive |
| `skill-tree:cvss-score` | A CVSS score and vector for one finding you already have | Reasoned metric by metric; a script does the maths |

Run this for breadth; hand the highs that need proof to adversarial-review (Claude only, and
the user triggers it). `/security-review` is a Claude slash command; on other hosts skip it.

## 1. Pick the scope

- **Diff** (default when the branch has changes): `git diff --name-only --diff-filter=d
  <base>...HEAD`, where `<base>` is the upstream or `origin/main`. Review changed lines, but
  read enough of each file to judge them (an ownership check may live in a helper).
- **Repo**: the user says "whole repo", or there's no diff. Start from entry points: route
  handlers, Lambda handlers, IaC templates, CI workflows, manifests.

## 2. Run the checker

```bash
skill-tree owasp-review .                          # a repo (honours .gitignore)
git diff --name-only --diff-filter=d origin/main... | xargs -r skill-tree owasp-review
skill-tree owasp-review . --json                   # same findings, machine-readable
skill-tree owasp-review cdk.out/                   # synthesized CDK templates (skipped by default)
skill-tree owasp-review . --api                    # API mode: group by API1-API10 (2023)
```

**Claude:** on a whole repo, delegate the run to the `checker-summarizer` subagent and ask it
to keep each hit's rule, file:line and category. **No subagents:** run it yourself.

If `skill-tree` isn't on `PATH`:
`"${CLAUDE_PLUGIN_ROOT:-${SKILL_TREE_DIR:-$HOME/projects/skill-tree}}/skills/owasp-review/scripts/owasp-review"`.

Exit `0` = no hits, `1` = hits, `2` = a path doesn't exist or nothing scannable was found.
Each hit has a rule id, a 2025 category, severity, CWE, file:line, the line (secret values
masked), a `fix:` and an OWASP `ref:`. On a directory scan, a trailing NOTES block covers
repo-level gaps (AWS IaC with no CloudWatch alarm or CloudTrail trail; an API Gateway API with
no throttling, usage plan or WAF rate rule, API4). With `--api`, hits group by API risk (each
line also shows its 2025 category); rules with no API risk, such as injection and XSS, print
last under "Not in the API Top 10". `--json` always carries both `category` and `api`.

Hits are **leads, not verdicts**. Open each one and confirm it: a `verify=False` in a test,
an `AuthorizationType: NONE` on a CORS `OPTIONS` method, or a fake key in a fixture are false
positives -- drop them and say why in one line. A line can opt out with
`owasp-review: ignore` in a comment; treat existing ignores as claims to check, not facts.

## 3. Read for what grep can't see

The checker covers the greppable half. The rest is reading, and it holds most of the highs.
For each category in scope, open its reference for what to read for, bad/good pairs in
Python and TypeScript, and AWS checks:

| 2025 | Reference | Read especially for |
| --- | --- | --- |
| A01 Broken Access Control | [a01](references/a01-broken-access-control.md) | IDOR (record loaded by id, no owner check), SSRF, IAM scope |
| A02 Security Misconfiguration | [a02](references/a02-security-misconfiguration.md) | debug/CORS/cookies, secrets in Lambda env, XXE |
| A03 Software Supply Chain Failures | [a03](references/a03-supply-chain.md) | lockfiles + `npm ci`, install scripts, CI action pins |
| A04 Cryptographic Failures | [a04](references/a04-cryptographic-failures.md) | password hashing, token randomness, JWT verification |
| A05 Injection | [a05](references/a05-injection.md) | SQL/PartiQL/Dynamo expressions, shell, XSS sinks |
| A06 Insecure Design | [a06](references/a06-insecure-design.md) | client-trusted prices/roles, rate limits, races |
| A07 Authentication Failures | [a07](references/a07-authentication-failures.md) | routes with no authorizer, literal secrets, token checks |
| A08 Software or Data Integrity Failures | [a08](references/a08-integrity-failures.md) | deserialization, mass assignment, unsigned webhooks |
| A09 Security Logging and Alerting Failures | [a09](references/a09-logging-alerting.md) | secrets/events in logs, missing alarms |
| A10 Mishandling of Exceptional Conditions | [a10](references/a10-exceptional-conditions.md) | fail-open `except`, stack traces to clients |

Load only the references for categories the code touches: a React-only diff doesn't need A03's
CI section. For a whole repo, A01, A05 and A07 are where the highs usually are.

**API** mode: [references/api/mapping.md](references/api/mapping.md) lists `api1`..`api10`
(same shape, FastAPI/Flask and Express/Hono pairs, API Gateway + Lambda checks) with what to
read for in each. API1, API3 and API5 hold the highs and none is greppable: read every handler
that takes an id or returns a model.

## 4. Severity

- **high**: exploitable over the network by an unauthenticated or low-privilege caller, or it
  exposes credentials or other users' data: injection, IDOR, SSRF, missing auth, wildcard IAM,
  public bucket, a real secret in code, unsafe deserialization of request data, fail-open
  authz.
- **medium**: needs a precondition or widens the blast radius: weak hashing, permissive CORS,
  debug flags, unpinned dependencies, secrets in logs, stack traces to clients, no
  throttling or page-size cap, mass assignment where no sensitive field is writable yet.
- **low**: defense in depth and hygiene: swallowed errors, log injection, missing SRI on a
  first-party CDN.

Raise or lower the checker's default when context says so (a `pickle.loads` on a file the
build wrote is low; a `Math.random()` session id is high) and say why. If the severity hinges
on intent the code doesn't show (is this route meant to be public?), report the lower level
and name the condition; don't write a conditional high.

## 5. Report

Group by 2025 category in list order, highest severity first within each. One row per
confirmed finding. **Where** is `file:line`; for something absent (no alarm, no lockfile) use
the line or file where it belongs. Head each category with its URL exactly as the reference
gives it -- the `https://top10.owasp.org/2025/...` form, not a guessed one:

```markdown
### A01:2025 Broken Access Control — https://top10.owasp.org/2025/A01_2025-Broken_Access_Control/
| Sev | Where | Issue | Fix |
| --- | --- | --- | --- |
| high | `handlers/orders.py:14` | Order loaded by path id with no owner check (IDOR, CWE-639) | Key the lookup on the caller's `sub`; 404 when it isn't theirs |
```

**API** mode: group by API risk in list order, head each with its URL as the reference gives
it (the `https://owasp.org/API-Security/editions/2023/en/0xa...` form), and add the 2025
category in the Issue cell so the finding maps both ways. Findings with no API risk
(injection, XSS, supply chain, logging) go last under their 2025 heading.

```markdown
### API3:2023 Broken Object Property Level Authorization — https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/
| Sev | Where | Issue | Fix |
| --- | --- | --- | --- |
| high | `app/routes/users.py:31` | `PATCH /me` sets every body key on the user, incl. `role` (mass assignment, CWE-915; A08:2025) | Bind a `ProfileIn` model with `extra='forbid'` listing only writable fields |
```

Then, briefly:

- **Dropped leads**: checker hits judged false positives, one line each with the reason.
- **Not checked**: categories or areas you didn't cover and why (e.g. "A03: no CI config in
  this diff").
- A clean result is a valid result. Say "no high findings" plainly; don't pad with generic
  advice to fill a category.
