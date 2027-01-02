# skill-tree

My LLM agent skills, with the implementation behind each one (CLIs, tests, hooks), not just the
playbook. Portable across repos and machines, and across Claude Code and GitHub Copilot CLI —
both read the same `SKILL.md` spec.

## Workflow (idea → ship)

Many skills here chain into one engineering loop, adapted from Matt Pocock's
[AI Hero](https://www.aihero.dev/) skills. Each is human-invoked (`/skill-tree:<name>` in
Claude, `/<name>` in Copilot); `skill-tree help` prints the same map.

```mermaid
flowchart LR
    grill[grill-for-planning] --> domain([domain-modeling]) --> proto([prototype]) --> design([codebase-design]) --> spec[to-spec] --> tickets[to-tickets] --> impl[implement] --> review[two-axis-review]
    handoff[handoff] -.-> tickets & impl
    verify[verify] -.-> review
```

Rounded nodes are optional but usually worth it.

| Step | Skill | Output |
| --- | --- | --- |
| 1. Stress-test the idea | `grill-for-planning` | Shared understanding, decision tree |
| 2. (Optional) Pin down terms | `domain-modeling` | `CONTEXT.md` glossary, ADRs |
| 3. (Optional) Answer a design question | `prototype` | Throwaway HTML demo or variant route |
| 4. (Optional) Place the seams | `codebase-design` | Deep-module interfaces, test seams |
| 5. Write it down | `to-spec` | Spec (synthesis only, no interview) |
| 6. Slice it | `to-tickets` | Vertical-slice tickets with blocking edges |
| 7. Build | `implement` | TDD by default, verified proof it works, HITL by default |
| 8. Review | `two-axis-review` | Standards + Spec axes, in parallel |

Alongside: `handoff` (carry state across sessions), `verify` (back done-claims with
evidence). `domain-modeling` stays live after step 2 — revisit it whenever a term drifts.

To run the loop step by step instead of by hand, use `skill-tree run "idea"`. It drives the
steps through the Copilot or Claude Code CLI and pauses for your approval. Flows are TOML files you can
extend and patch per machine or per repo. See [docs/run.md](docs/run.md).

## Installing

**Requirements:** bash, [uv](https://docs.astral.sh/uv/) (every bundled CLI runs through it).
Optional: `gh` (`debug-ci`, `repo-audit`), `jq` (status line), `fzf` (pickers). A missing
optional tool disables that one feature; hooks stay silent rather than erroring.

**Claude Code:**

```
/plugin marketplace add dannybrown37/skill-tree
/plugin install skill-tree@skill-tree
```

Every skill is then `skill-tree:<name>`. Manual clone: run `scripts/install.sh` yourself.

**What it changes on your machine.** The plugin's hooks ([hooks/hooks.json](hooks/hooks.json))
run on every session start:

- `scripts/install.sh` symlinks `skill-tree` and `handoff` into `~/.local/bin/`, adds bash
  completion, links `~/.claude/statusline-command.sh`, and **sets `statusLine` in
  `~/.claude/settings.json`** (replacing any status line you had). Idempotent; never
  overwrites a file or symlink it didn't create.
- `scripts/check_plugin_update.sh` checks GitHub at most hourly and runs
  `claude plugin update` when a newer commit is on `main`.
- `handoff_session_start.sh` prints the current repo's `docs/handoffs/<branch>/CURRENT.md`
  into context, if one exists.

**Try it (5 minutes):**

```bash
skill-tree doctor         # where it's installed and what it wired up
skill-tree list           # every skill, one line each
skill-tree show verify    # read a playbook without starting a session
```

Then in a Claude session: `/skill-tree:grill-for-planning <an idea>` to start the loop above,
or ask "did that actually work?" after a change to see `verify` trigger on its own.

**Mods (Claude Code only):** our own mods live in `mods/<name>/`; third-party mods are listed
in this marketplace, each pinned to a reviewed commit — bumping a `sha` in
`.claude-plugin/marketplace.json` is the upgrade path.

```
/plugin install fleet-crew@skill-tree
/plugin install savvy-progress@skill-tree
/plugin install savvy-flow@skill-tree
```

`fleet-crew` ([mods/fleet-crew](mods/fleet-crew/README.md)): `/crew` opens a panel where each
[fleet](https://github.com/dannybrown37/dotfiles/blob/main/docs/fleet.md) agent is a little
animated character picked by its repo, with its steps, time so far and time left. Click one to open it;
a sound says when one needs you. `/clear` sends finished and idle agents home (worktrees and branches stay).

| Mod | Upstream | What it does |
| --- | --- | --- |
| `savvy-progress` | [JohnnyVizz/claude-kit](https://github.com/JohnnyVizz/claude-kit/tree/main/plugins/savvy-progress) | Progress bar above the prompt, live subagents panel (`/agents-info`) |
| `savvy-flow` | [JohnnyVizz/claude-kit](https://github.com/JohnnyVizz/claude-kit/tree/main/plugins/savvy-flow) | `/savvy-flow <task>`: plans, delegates to tiered `savvy-*` workers, reviews; feeds `savvy-progress` |

**Copilot CLI:**

```bash
curl -fsSL https://raw.githubusercontent.com/dannybrown37/skill-tree/main/scripts/bootstrap.sh | bash -s -- --copilot
```

Details (bare names, generated hooks, auto-update): [docs/copilot.md](docs/copilot.md).

## Skills

Each lives at `skills/<name>/` with its own `SKILL.md`, `scripts/`, and `references/`.

<!-- skills:start -->
| Skill | What it does |
| --- | --- |
| `a11y-review` | Review a web UI diff or repo for WCAG 2.2 accessibility (A/AA) — \"is this accessible\", \"a11y review\", \"check this against WCAG\", \"will screen readers / keyboard users manage this\", \"is this OK on mobile for accessibility\". Reports each finding by success criterion, level and file:line with a fix and a W3C link, including what's new in 2.2 (target size, dragging, focus not obscured, accessible authentication). React/TSX and plain HTML/CSS. Read-only. Not visual design — that's skill-tree:ui-designer. |
| `adr` | Record an architecture decision that has been made as a short file in docs/adr/NNNN-title.md — \"write an ADR for this\", \"record this decision\", \"document why we chose Postgres over Mongo\", \"we're replacing that decision, supersede the old ADR\", \"pull the decisions out of this chat into ADRs\". One page each: status, context, options considered, decision, consequences with the downsides. Follows the repo's existing ADR folder and format, links superseded records both ways, and says so when nothing in the chat is worth recording. Never invents a reason or an option nobody weighed. Not for working out a proposal before the decision is made (skill-tree:design-doc), or for saving where a session stands so another can pick it up (skill-tree:handoff). |
| `adversarial-review` | Manually-triggered red-team review of the current branch's diff. Constructs real failing inputs/races/states rather than checklist-verifying. |
| `api-design-review` | Review an HTTP API from its clients' side, before or after it has users — \"review this API\", \"is this a breaking change\", \"what should this endpoint return\", \"review my OpenAPI file\", \"how do we version this\". Writes the 3 most common client calls and shows where they hurt; for a change, marks each difference breaking, risky or safe, with the client that would break. Covers resources and names, methods and status codes, one error shape (RFC 9457), paging and filters, partial updates, idempotency keys, long jobs, dates, money, ids, enums and nulls, caching, ETags and lost updates, versions, and docs with examples. Keeps the API's own style and says when a rule is taste. Returns a short ranked table: problem, file:line, why it matters, smallest fix, how to prove it. Read-only. Not API security (owasp-review), interfaces inside code (codebase-design), a full change proposal (design-doc), retiring an API (deprecation-plan), failure under load (reliability-review), GraphQL or gRPC. |
| `bro` | Restate the last message in a more grokable way |
| `cli-ergonomics` | CLIs should be incredibly easy for humans to run. Invoke when creating a new CLI or subcommand a human will run (incl. a script promoted out of one-off use), or when the user asks for a CLI review. Not for edits to existing commands. Covers the argument-handling ladder (help over error, TTY-guarded prompts, fzf selection, echoing the replayable command) and the hard `--version` requirement. Not for pure-library or single-purpose CI-only scripts. |
| `codebase-design` | Shared vocabulary for designing deep modules. Invoke when designing or improving a module's interface, finding deepening opportunities, deciding where a seam goes, or making code more testable — \"is this the right seam\", \"design this interface\", \"why does this feel shallow\". Not HTTP endpoints and their clients (skill-tree:api-design-review). |
| `cvss-score` | Score a security hole that is already known with CVSS v4.0 (and v3.1), with a reason and evidence for every answer — \"what's the CVSS score\", \"score this vulnerability\", \"is this really a 9.8\", \"explain this CVSS vector\", \"write the vector for this finding\", \"how urgent is this CVE for us\", \"convert this 3.1 score to 4.0\". The model picks each metric from code, advisory or deployment; a script does the maths and checks the vector. Says when a reported \"vulnerability\" is a plain bug with nothing to score, names missing facts and shows the score both ways, compares vendor and NVD scores for a CVE, and adds Threat, Environmental, EPSS and CISA KEV for what to fix first. Returns a scorecard: vector, score, band, metric table, what would change it. Read-only. Not for finding holes (skill-tree:owasp-review, /security-review), risks in a design (skill-tree:threat-model) or proving a hole is real (skill-tree:adversarial-review). |
| `debug-ci` | Fix a GitHub Actions run that has failed — e.g. \"why did CI fail\", \"the build is red\", \"check the Actions run\", \"/debug-ci\". Fetches the failure logs via `gh`, diagnoses the root cause, and fixes it locally. User will review and push. Not for writing up an outage (skill-tree:postmortem). |
| `debug-hooks` | Invoke to list or debug Claude Code or Copilot CLI hooks — \"what hooks do I have\", \"is my hook firing\", \"why did that run twice\". Merges every hook source (settings, plugins, Copilot) into one list. Not for git or pre-commit hooks. |
| `deprecation-plan` | Plan how to retire something people may still use: a tool, API or endpoint, feature, flag, package, dependency, service or whole repo — \"how do we get rid of this\", \"plan the sunset of v1\", \"can we delete this safely\", \"who still uses this\", \"deprecate this package\", \"we want to drop this dependency\", \"archive this repo\". Finds every user with evidence, picks a migration path, and writes a short plan file: verdict, users, ASCII timeline with warnings and gates, removal checklist, rollback for each stage, and what to archive. Plans only; removes nothing. Not for cutting a big branch into PRs (skill-tree:split-pr), changing a live DynamoDB table, index or key (skill-tree:dynamodb-migrations), or designing the new thing that replaces it (skill-tree:design-doc). |
| `design-doc` | Write a one-page design doc or RFC for a change, before the code — \"write a design doc for this\", \"draft an RFC\", \"write up the options and trade-offs for X\", \"I need a design proposal the team can review\". Reads the code first and asks only what the code can't answer. Covers problem, goals and non-goals, 2-3 real options with trade-offs, the pick and why, ASCII flow diagrams, risks, rollout and rollback, open questions. Saves to docs/design/ in the target repo. Not for an interview that shapes a vague idea (skill-tree:grill-for-planning), security risks in a design (skill-tree:threat-model), recording one decision already made (skill-tree:adr), or a build-ready spec of settled work (skill-tree:to-spec). |
| `domain-modeling` | Build and sharpen a project's domain model. Invoke when discussing codebase terminology, writing or editing a CONTEXT.md, or recording or editing an ADR — \"what do we mean by X\", \"define our terms\", \"write an ADR for this\". |
| `dynamodb-cost-audit` | A DynamoDB bill needs to come down, or a table needs an efficiency review — \"why is Dynamo so expensive\", \"audit this table for cost\". Ordered audit from biggest lever to smallest, with the thresholds that decide each call. Manual-only because it is expensive. |
| `dynamodb-migrations` | Evolve a DynamoDB table that is already live: \"add a GSI\", \"backfill this attribute\", \"change the projection on an index\", \"migrate to a new key design\", \"how do I do this without downtime\", \"do we need to backfill or can we let it drift\". Ordered playbooks per evolution type, plus stream and backfill hazards. |
| `dynamodb-modeling` | Design a DynamoDB table or review one before it ships: \"what should my partition key be\", \"do I need a GSI here\", \"is this single-table design right\", \"review my access patterns\", or any new table/entity in a Dynamo-backed service. Access-pattern-first modeling, key strategies, index choice, and the anti-patterns that show up in review. |
| `grill-for-planning` | Stress-test a vague plan, decision, or idea before it's written down — \"grill me on this\", \"poke holes in this idea\", \"help me think this through\". Round-based interview that maps the idea into a decision tree and works it to a shared understanding. For prepping a specific artifact (RFC/PR/promo packet) against a review panel, use skill-tree:grill-for-quality instead. |
| `grill-for-quality` | Prep a specific artifact (design doc, PR/diff, promo packet, slides, or an entire codebase) for a real review panel, interview, or presentation — \"grill me on this RFC\", \"quiz me for promo\". Adaptive adversarial interview that pushes on real weak points. For stress-testing a vague plan or decision that isn't written down yet, use skill-tree:grill-for-planning instead. |
| `grill-for-visualization` | Turn an idea into a polished coded video (product showcase or system/concept explainer) — \"make an animation of how X works\", \"visualize this for a demo\", \"grill me for a visualization\". Round-based interview about what to show, a storyboard the user approves, then a React project that renders an MP4, with the source kept editable. For stress-testing a plan with no video at the end, use skill-tree:grill-for-planning instead. |
| `handoff` | A session needs to end or continue elsewhere — \"write a handoff\", \"I'm running low on context\", \"continue where we left off\". Writes and resumes a handoff that survives compaction. |
| `impact-summary` | Turn a date range of someone's merged PRs and commits, across repos, into an impact summary for a promotion packet or self-review — \"write my self-review for H2\", \"what was my impact this quarter\", \"build my promo packet from my PRs\", \"brag document for this year\", \"summarize what I shipped since March for my review\". Collects with `gh`, groups by theme, and leads with outcomes over output: what changed, for whom, the number, the evidence link, and the person's own part. Says where a number is missing instead of inventing one. Read-only. Never a blog post, post or announcement. Not for judging the code (skill-tree:two-axis-review), planning what to do next (skill-tree:to-tickets or a backlog refill), being quizzed on a finished packet (skill-tree:grill-for-quality), or a changelog or release notes. |
| `implement` | Implement a ticket or spec — \"build this\", \"implement the next ticket\", \"start working\". TDD by default at pre-agreed seams, typechecks regularly, and presents verified work for review. Human-in-the-loop by default; pass 'autonomous' to work the full frontier with guardrails. |
| `ios-shortcut` | Make an iOS/macOS Shortcut by writing its plist — \"make a Shortcut that…\", \"build a .shortcut file\", \"generate a Shortcuts plist\", \"automate this on my iPhone\". Covers action identifiers, variable wiring (OutputUUID / attachmentsByRange), control flow, and a checker that catches broken wiring before import. Signing needs a Mac. |
| `node-style` | Read before writing Node, TypeScript, or JavaScript code. Covers type safety, ESLint, error handling, testing (Jest/Vitest), and package management. |
| `observability-review` | Review what an app records about itself, and whether that explains a failure — \"review our logging\", \"are these logs useful\", \"what should we measure\", \"add tracing\", \"could we debug this in production\", \"why can't we tell what went wrong\". Picks 3 likely failures and walks each from \"a user says it broke\" to the cause, using only what is recorded. Covers structured logs and levels, request ids across calls, jobs and queues, swallowed and doubled errors, private data and secrets in telemetry, metric types and exploding labels, histograms, traces and sampling, jobs that stop silently, browser errors, cost and retention. Scales to the app: good logs and a last-run page can be enough. Returns a short ranked table: problem, file:line, why it matters, smallest fix, how to prove it. Read-only. Not how a service fails, SLOs or which alerts should exist (reliability-review), Lambda logging set-up (serverless-review), a full security pass (owasp-review), or debugging a live bug. |
| `open-pr` | Open a pull request that a busy reviewer can understand in 30 seconds, or write or fix its description — \"open a PR\", \"ship this\", \"write the PR description\", \"this PR body is too long\", \"add a diagram and screenshots to the PR\". One sentence first, then a Mermaid diagram, screenshots for visible changes, and at most 5 bullets. Checks the diff, text and pictures for secrets and personal data before anything is pushed. Not for cutting a big branch into several PRs (skill-tree:split-pr), or commenting on someone else's PR (skill-tree:review-others). |
| `owasp-review` | Review a diff or a repo for OWASP Top 10:2025 risks, or an API against the OWASP API Security Top 10 (2023) — \"check this against the OWASP Top 10\", \"OWASP review\", \"API security review\", \"any IDOR / BOLA / mass assignment / SSRF / injection here\", \"is this IAM policy too broad\". Reports each finding by 2025 category (or API1-API10 risk), severity and file:line with a concrete fix, mapping 2017/2021 names onto 2025. Tuned for Python (FastAPI/Flask, boto3), TypeScript/Node (Express/Hono, React) and AWS serverless (Lambda, API Gateway, DynamoDB, IAM, S3). Read-only. Reviews code and IaC that exist; a design or plan is skill-tree:threat-model, and an API's shape, status codes or breaking changes are skill-tree:api-design-review. Not the red-team pass — that's skill-tree:adversarial-review. |
| `postmortem` | Write a short, blame-free postmortem of an outage or a bad bug that has already happened — \"write a postmortem\", \"incident report\", \"root cause write-up\", \"what do we learn from this outage\", \"blameless retro on this bug\". Gathers evidence first (git, PRs, CI runs, logs, pasted chat), then asks only what it can't answer. One to two pages: impact in numbers, sourced timeline, how it was found, several contributing causes, what went well and badly, luck, and a few strong actions. Marks missing facts, owners and dates instead of inventing them; roles, not names; says when none is worth writing. Saves to docs/postmortems/, never posts. Not for fixing a red CI run (skill-tree:debug-ci), how a service could fail before it does (skill-tree:reliability-review), recording a decision (skill-tree:adr), or security risks in a design (skill-tree:threat-model). |
| `prototype` | The user wants a throwaway prototype to answer a design question — \"sanity-check this state model\", \"try a few layouts for this page\", \"does this logic feel right\". Picks a shareable-HTML logic demo or a switchable-variant UI route based on the question, then makes sure the prototype survives as a primary source instead of rotting in main. |
| `pwa-review` | Review a Progressive Web App's service worker, web app manifest and offline story — \"review our PWA\", \"is this service worker safe\", \"why do users get a stale version after deploy\", \"why can't I install it\", \"offline data vanishes on iPhone\", \"PWA review\". Checks SW lifecycle and updates (skipWaiting/clients.claim, stale clients, versioned caches, sw.js HTTP caching, scope), caching strategies per resource type, navigation fallback, opaque responses and quota, storage persistence and Safari eviction, manifest fields and icons (maskable, apple-touch-icon), iOS gaps vs Chrome, push, and private API responses in Cache Storage, against the W3C specs, MDN, web.dev, WebKit and Chrome docs. Reports severity, file:line, fix and a source link. Read-only. Not general site-launch checks (site-launch) or WCAG (a11y-review). |
| `python-style` | Read before writing Python code. Covers type hints, naming, error handling, tooling (uv, pytest, ruff), and testing conventions. |
| `reliability-review` | Review a service, app or design for how it fails — \"what happens when this API is down\", \"is this ready for production\", \"reliability review\", \"are our retries safe\", \"could this cause a retry storm\", \"would we know if it broke\", \"can we restore this backup\". Covers timeouts, retries with backoff and jitter, idempotency, overload and load shedding, cascading failure, graceful degradation, health checks, SLOs and useful alerts, safe rollout and rollback, and backup plus restore, from Google's SRE books, the Amazon Builders' Library and the AWS Reliability Pillar. Scales the advice to the app, from one person's box to a fleet. Returns a short ranked table: how it fails, where, what the user sees, smallest fix, how to prove it. Read-only. Not Lambda event sources, SQS batching or DLQ wiring (serverless-review), security (owasp-review), whether logs, metrics and traces can explain a failure (observability-review), a live bug (debug it), or writing up a past outage (postmortem). |
| `repo-audit` | Sanity-check a repo against the owner's quality preferences — pre-commit hooks, type checking, linting, test coverage, CLI ergonomics, secrets hygiene, dependency pinning, CLAUDE.md freshness, default-branch protection, auto-merge. Reports what's missing or drifted, doesn't fix it. |
| `review-others` | Draft kind, useful review comments on someone else's pull request — \"review my teammate's PR\", \"I was asked to review this PR\", \"help me write review comments\", \"should I approve this\", \"is my review too harsh\", \"clean up my review notes before I post them\". Returns a verdict, a summary to post, and ranked comments (must-fix, should, nit, praise), each with a Conventional Comments label, the reason, a suggested change and a tone check. Drafts only: you post them, it never does. Not a bug hunt on your own diff (the built-in `/code-review`), a standards-and-spec check (skill-tree:two-axis-review), or a security review (skill-tree:owasp-review). |
| `serverless-review` | Review AWS Lambda serverless code and its IaC — \"review this Lambda\", \"is this SQS consumer safe\", \"check our SAM/CDK/Terraform for Lambda problems\", \"why is this function retrying forever\", \"serverless review\". Python and TypeScript handlers with SAM, CDK or Terraform. Checks init code and cold starts, batching and partial batch responses, timeouts vs visibility timeouts, retries, DLQs and on-failure destinations, idempotency, recursion, least-privilege IAM, secrets and structured logging, against the AWS Well-Architected Serverless Lens and the Lambda developer guide. Reports severity, file:line, fix and an AWS doc link. Read-only. Not table design (dynamodb-modeling), an OWASP pass (owasp-review), how a service outside Lambda fails, backups and rollout (reliability-review), or logs, metrics and traces outside Lambda (observability-review). |
| `site-launch` | Quality checks before a website goes live, or for auditing one that already is — \"is this ready to ship\", \"why does my link look blank when I share it\", \"the site has no analytics\", \"add an RSS feed\". The checklist of things a site needs that aren't visible on the page itself. |
| `skill-audit` | Invoke when reviewing a repo's skills or references for structural drift — e.g. \"review my skills\", \"audit skills/references\", \"is this a skill or a reference\", \"are my skills bloated/stale\", or after adding/renaming a skill. Works against either the `.claude/skills/` (dotfiles-style) or top-level `skills/` (skill-tree-style) layout. |
| `split-pr` | Break a large branch into small, atomic, reviewable PRs, usually stacked. Use when the user says \"this branch is huge\", \"split this PR\", \"break this into atomic PRs\", \"stack these\", or \"/split-pr\". Plans the cut, waits for approval, then builds the branches, verifies each one, and opens the stacked PRs. |
| `sql-review` | Review SQL tables, queries and live schema changes, with SQLite in depth and Postgres second — \"review this schema\", \"why is this query slow\", \"do I need an index\", \"is this migration safe\", \"database is locked\", \"SQLite review\". Covers keys, types, constraints and NULLs; index column order, covering, partial and unused indexes; reading query plans; N+1 queries; paging; transactions and isolation; changing a live table with a way back; and SQLite's WAL, busy timeout, single writer, foreign keys, STRICT, ALTER TABLE limits, FTS5 and safe copies. Proves each point on a made-up database with a before-and-after query plan, and never opens your real one. Returns a short ranked table: problem, file:line, why it matters, smallest fix, how to prove it. Read-only. MySQL is out of scope. Not DynamoDB (dynamodb-modeling, dynamodb-migrations), a wide security review (owasp-review), or backup and outage planning (reliability-review). |
| `static-preview` | Put a branch of a static site on a live link, built on this machine and deployed to Cloudflare Pages — \"preview this PR\", \"deploy a preview\", \"give me a live link for this branch\", \"clean up old previews\", \"add previews to this repo\". Runs the project's own preview command, or sets one up. Only when the user asks for a preview: never as a step of opening, updating or reviewing a PR. |
| `test-quality-review` | Review existing tests for the ones that pass but prove little — \"are these tests any good\", \"review my tests\", \"why didn't the tests catch this\", \"is this test flaky\", \"what's untested here\", \"we have 90% coverage and still ship bugs\". Proves a weak test by breaking the code in a throwaway copy and showing the test still passes. Finds tests that can't fail, asserts on mocks or on the code's own output, tests tied to internals, missing edges and error paths ranked by risk, flaky causes, wrong test size, snapshot abuse, unclear failures and slow suites. Python (pytest) and TypeScript (Vitest, Jest, Playwright) first. Returns a short ranked table: problem, file:line, why it matters, smallest fix, how to prove it. Read-only. Not for writing a feature test-first (skill-tree:implement), a red CI run (skill-tree:debug-ci), whether a thing works now (skill-tree:verify), or repo set-up such as coverage floors (skill-tree:repo-audit). |
| `threat-model` | Find the security and privacy risks in a design, plan, RFC or existing system before code is written — \"threat model this\", \"what could go wrong security-wise with this plan\", \"is this design safe to build\", \"where are the trust boundaries\", \"run STRIDE on this\", \"LINDDUN / privacy threats\", \"who could abuse this feature\". Draws an ASCII data-flow diagram with trust boundaries, walks STRIDE per element (LINDDUN when personal data is involved), and returns a short ranked table: threat, where, who, impact, fix, how to check. Read-only. For code that already exists (a diff, a repo, IDOR/injection hunting, the OWASP Top 10) use skill-tree:owasp-review; for non-security planning use skill-tree:grill-for-planning. |
| `to-spec` | A conversation has settled on what to build and it's time to turn it into a written spec — \"turn this into a spec\", \"write this up\", \"spec this out\". Synthesis only: no interview. Pairs well with skill-tree:grill-for-planning, which is where the settled understanding usually comes from. |
| `to-tickets` | Break a spec, plan, or conversation into tracer-bullet vertical-slice tickets with blocking edges — \"turn this into tickets\", \"break this down\", \"what's the work?\". Pairs with skill-tree:to-spec upstream and skill-tree:handoff downstream. |
| `tui-screenshots` | Use for generating or refreshing TUI screenshots for docs — \"regenerate the screenshots\", \"the README screenshots are stale\". Drives a Textual/TUI app headlessly and exports SVG. Not for reading a user's screenshot. |
| `two-axis-review` | Two-axis review of changes since a fixed point (commit, tag, HEAD~N, or default HEAD~1): Standards (does the code follow this repo's conventions?) and Spec (does the code do what it should?). Axes run as parallel sub-agents so neither masks the other. Use when the user says \"review against the spec\", \"does this follow our conventions\", \"standards and spec review\", or \"two-axis review\". Not a correctness bug hunt — that's the built-in `/code-review`. |
| `ui-designer` | Design or restyle a web UI — landing pages, dashboards, docs sites, app chrome — or when the user asks why a site \"looks generic\", \"looks like a template\", or wants it to feel intentional. A running list of design lessons learned, applied as rules rather than suggestions. |
| `verify` | Verify before answering whether something works, still passes, is gone, is used, or is correct — and whenever the user says \"can you confirm\", \"are you sure\", \"did that actually work\", or reports something is \"still\" broken. Produces the answer plus the evidence that would have falsified it. A failed GitHub Actions run is skill-tree:debug-ci instead. |
| `wait-what` | Stop. Your plan/idea did not land. Re-pitch it. |
| `web-perf-review` | Find why a web page is slow to load, jumps around or freezes when used, and prove the fix with numbers — \"why is this page slow\", \"review our web performance\", \"improve Lighthouse\", \"LCP / INP / CLS is bad\", \"the page freezes on a phone\", \"is our bundle too big\". Measures first, several runs on the same slowed-down phone, names the cause from a trace, changes one thing in a throwaway copy and measures again; a change smaller than the noise is not a win. Covers LCP by its parts, INP and long tasks, layout shift, render-blocking files, code splitting, images and fonts, caching and compression, third-party scripts, long lists, forced layout, repeated React renders and growing memory. Measures only local builds or sites the user owns. Returns a short ranked table: problem, file:line, why it matters, smallest fix, how to prove it. Read-only. Not slow SQL (sql-review), service workers and offline (pwa-review), pre-launch checks (site-launch) or a service failing under load (reliability-review). |
<!-- skills:end -->

## More

- [`skill-tree` CLI](docs/cli.md) — one shell entry point for every skill and script
- [`skill-tree run`](docs/run.md) — run a flow of skills via Copilot or Claude, with gates and layered flows
- [Handoffs and the backlog](docs/handoff.md)
- [Dev mode](docs/dev-mode.md) — point the installed plugin at this checkout while authoring
- [Copilot CLI](docs/copilot.md)

## Testing

```bash
just qa           # lint + tests, the same checks CI runs
skill-tree test   # tests only
just eval <skill> # behavioral evals in evals/<skill>/ (calls Claude, spends tokens)
```

Pre-commit runs ruff, ty, shellcheck, and `scripts/check_skill_structure.py`; the test suite
runs at pre-push.

## License

MIT — see [LICENSE](LICENSE). `skills/ios-shortcut/references/` is vendored from
[drewocarr/generate-shortcuts-skill](https://github.com/drewocarr/generate-shortcuts-skill)
(MIT); see its [NOTICE](skills/ios-shortcut/references/NOTICE.md).
