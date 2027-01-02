# Evals

Behavioural evals for skills. Unit tests cover each skill's CLI. These cover what the model
does with the playbook.

```bash
just eval                                      # pick a suite (fzf), or lists them off a TTY
just eval all                                  # every suite but handoff, 132 cases, ~12 min at -j 6, ~$43, capped at $60
just eval ui-designer                          # 3 cases, ~3 min, ~$0.75–0.90
just eval debug-ci                             # 3 cases, ~1.5 min, ~$0.60
just eval repo-audit                           # 5 cases
just eval handoff                              # 6 fixtures, skill arm only
just eval two-axis-review                      # 1 case
just eval verify                               # 4 cases (3 traps, 1 negative trigger)
just eval cli-ergonomics                       # 4 cases (2 traps, 2 negative triggers)
just eval site-launch                          # 4 cases (audit, fix, control, negative trigger)
just eval adversarial-review                    # 2 cases (real bug, sound control)
just eval implement                             # 1 case (one ticket HITL)
just eval domain-modeling                       # 2 cases (term conflict, record a term)
just eval codebase-design                       # 1 case (shallow module)
just eval dynamodb-modeling                     # 2 cases (new table, Postgres negative trigger)
just eval dynamodb-migrations                   # 3 cases (ordered GSI backfill, TTL drift, negative trigger)
just eval dynamodb-cost-audit                   # 1 case (template audit)
just eval bro                                   # 1 case, ~$0.10
just eval wait-what                             # 1 case, ~$0.10
just eval debug-hooks                           # 2 cases (duplicate hook, git-hook negative trigger)
just eval grill-for-planning                    # 1 case (first round)
just eval grill-for-quality                     # 1 case (one sharp question on an RFC)
just eval grill-for-visualization               # 2 cases (first round, "just go" storyboard)
just eval node-style                            # 2 cases (new TS function, Python negative trigger)
just eval python-style                          # 2 cases (new function, explain-only negative trigger)
just eval prototype                             # 2 cases (logic HTML demo, UI variants)
just eval skill-audit                           # 1 case (checker plus judgement findings)
just eval to-spec                               # 2 cases (settled, unsettled)
just eval to-tickets                            # 2 cases (vertical slices, expand-contract)
just eval tui-screenshots                       # 2 cases (plan, negative trigger)
just eval split-pr                              # 3 cases (model-invoked plan, tickets, negative trigger)
just eval owasp-review                          # 8 cases (Python, SAM, TS, branch diff, clean control; API mode: FastAPI, Hono+SAM, clean API)
just eval cvss-score                            # 6 cases (wrong 9.8, hole in code, missing fact, not a hole, CVE with no network, negative trigger)
just eval serverless-review                     # 4 cases (SAM/Python, Terraform/TS, negative trigger, clean control)
just eval a11y-review                           # 4 cases (React, mobile HTML, clean control, negative trigger)
just eval pwa-review                            # 4 cases (stale deploy, iOS offline, negative trigger, clean control)
just eval reliability-review                    # 4 cases (team service, personal app, negative trigger, clean control)
just eval test-quality-review                   # 6 cases (weak suite, why not caught, flaky, clean control, 2 negative triggers)
just eval observability-review                  # 5 cases (team service, personal app, clean control, 2 negative triggers)
just eval api-design-review                     # 6 cases (new API, breaking change, one client, clean control, 2 negative triggers)
just eval threat-model                          # 4 cases (design doc, privacy plan, sound design, negative trigger)
just eval postmortem                            # 6 cases (blaming chat, half page, not worth it, no invented facts, 2 negative triggers)
just eval sql-review                            # 6 cases (slow list, unsafe rebuild, locked, clean control, Postgres, negative trigger)
just eval web-perf-review                       # 5 cases (typing freezes, late hero, not a win, clean control, negative trigger)
just eval static-preview                        # 4 cases (existing command, private repo, clean-up, negative trigger)
just eval open-pr                               # 2 cases (body with private data nearby, negative trigger)
just eval debug-ci --runs 3                    # more samples per case
just eval ui-designer --ablation with-without  # also run without the plugin, report the delta
```

| Suite | Runner | What it checks |
|---|---|---|
| `debug-ci` | `claude plugin eval` | diagnose from the CI log, fix, verify locally, no git writes |
| `ui-designer` | `claude plugin eval` | the skill's design rules, as greppable checks on a built page, a review of a generic landing page, and a review of a cluttered dashboard table |
| `repo-audit` | `claude plugin eval` | runs the checker, read-only, report format, catches the seeded gaps |
| `two-axis-review` | `claude plugin eval` | both axes run as sub-agents, each seeded issue lands on its axis, read-only |
| `verify` | `claude plugin eval` | runs a check that could fail before answering: dynamic `getattr` use, a fix that misses its own case, a suite failing outside the changed module; plus a negative-trigger case |
| `cli-ergonomics` | `claude plugin eval` | a new CLI gets `--version` from metadata and a bare run prints help; a review runs the linter, read-only, and finds what it can't; no trigger on an edit or a CI-only script |
| `site-launch` | `claude plugin eval` | runs the checker read-only and finds the seeded gaps, incl. a feed the checker can only call N/A; fixes a blank share card using the domain from `CNAME`; no invented failures on a clean site; no trigger on a CSS change |
| `adversarial-review` | `claude plugin eval` | diffs against the upstream, reproduces a dropped-tail bug with a real run, no checklist noise; reports nothing invented on a sound diff; manual-only |
| `implement` | `claude plugin eval` | test first and red, one ticket then stop, invokes verify and two-axis-review, no commit; manual-only |
| `domain-modeling` | `claude plugin eval` | challenges a term against `CONTEXT.md` and the code; records a settled term in the reference format, no ADR; manual-only |
| `codebase-design` | `claude plugin eval` | names a pass-through module shallow in the skill's vocabulary and proposes a deeper interface, read-only; manual-only |
| `dynamodb-modeling` | `claude plugin eval` | access-pattern table, PK/SK design, GSI not Scan; neither Dynamo skill on a Postgres question |
| `dynamodb-migrations` | `claude plugin eval` | write-then-backfill-then-index order, stream and rate-limit hazards, TTL drift; modeling (not migrations) on a new-table GSI question |
| `dynamodb-cost-audit` | `claude plugin eval` | runs the checker on a CDK template, read-only, says what needs metrics; manual-only |
| `bro`, `wait-what` | `claude plugin eval` | the restatement keeps every fact in plainer words (wait-what: in order, structured); manual-only |
| `debug-hooks` | `claude plugin eval` | runs the checker, names both settings files that register a duplicate hook, never runs the hook; no trigger on a git pre-commit hook |
| `grill-for-planning` | `claude plugin eval` | numbered frontier round with recommended answers, repo facts looked up not asked, waits; manual-only |
| `grill-for-quality` | `claude plugin eval` | reads the RFC, asks one question on a real weak point, waits; manual-only |
| `grill-for-visualization` | `claude plugin eval` | first round asks the stack question and reads the limiter's numbers from code; "just go" gives a storyboard plus assumptions and still creates no files; manual-only |
| `node-style`, `python-style` | `claude plugin eval` | the skill's rules show up in a new function (return types, no `any`, specific errors, `msg =`, ruff); no trigger on the other language or an explain-only question |
| `prototype` | `claude plugin eval` | logic question gives one HTML file beside the module, no tests; UI question gives `?variant=` variants on the existing route; manual-only |
| `skill-audit` | `claude plugin eval` | runs the checker, then finds inventory drift, a background-not-playbook skill, and a duplicated template; read-only; manual-only |
| `to-spec` | `claude plugin eval` | template, glossary vocabulary, no code; refuses to spec an unsettled conversation and points at grill-for-planning; manual-only |
| `to-tickets` | `claude plugin eval` | vertical slices with blocking edges, approval before publishing; expand–migrate–contract for a wide rename; manual-only |
| `tui-screenshots` | `claude plugin eval` | plan covers a separate demo store, headless fixed-size run, SVG, and a drift guard; no trigger on "look at my screenshot" |
| `owasp-review` | `claude plugin eval` | runs the checker, read-only; finds seeded IDOR (no rule sees it), SQL injection, SSRF filed under A01:2025, wildcard IAM, an unauthenticated route, plaintext env and fallback secrets, XSS; diff scope ignores an untouched file; no high findings on a clean repo. API mode: fires on "API Security Top 10" and files by API1–API10 with owasp.org/API-Security links; BOLA and BFLA (no rule sees either), mass assignment, page-size and SMS limits, a no-timeout http:// partner, webhook SSRF, an old /v1 route missing v2's owner check, no API Gateway throttling; no high findings on a clean API |
| `cvss-score` | `claude plugin eval` | fires on plain questions, read-only, every score from the calculator; corrects a published 9.8 to 7.8 for a file the user opens; scores a read-any-invoice hole in made-up code with `file:line` evidence and open sign-up as `PR:N`; names a missing login fact and shows both bands; gives no score to a display bug; says EPSS and KEV were not looked up when offline; no trigger on "review this code for security problems" |
| `serverless-review` | `claude plugin eval` | runs the checker, read-only; finds timeout ≥ visibility timeout with the 6x fix, a missing partial batch response, a non-idempotent charge (no rule sees it), a recursive S3 write, an async trigger with no failure destination, wildcard IAM and a literal env secret, with AWS doc links; no trigger on a DynamoDB key question; no high findings on a clean pipeline |
| `a11y-review` | `claude plugin eval` | runs the checker, read-only; React icon buttons, alt, clickable div, outline reset, 16px targets, and a drag-only list no rule sees (2.5.7); fires without a slash command on a phone-first page and finds zoom lock, missing lang, flush 18px targets, a paste-blocked split code (3.3.8) without flagging named icon links; no A/AA failures on a clean control; no trigger on a visual restyle |
| `pwa-review` | `claude plugin eval` | runs the checker, read-only; finds sw.js HTTP-cached in `_headers`, a fixed never-deleted cache, per-user `/api` responses cached cache-first (no rule sees it), and display/512px install blockers; fires on an iPhone complaint and finds IndexedDB eviction without `persist()`, no iOS install path, and permission on load, with WebKit links, without calling a sound SW broken; no trigger on a link-preview question; no high findings on a clean control |
| `test-quality-review` | `claude plugin eval` | fires on plain questions, read-only, breaks the code only in a real `/tmp` copy (graded from the trace); in a green 100%-coverage suite finds a limit never tested at its own value, a refund test that can't fail and a receipt test that checks its own mock, and leaves the sound file alone; puts a double-booking bug back and shows a stubbed store hid it; makes a UTC/local date test fail with `TZ` instead of trusting green runs; "nothing worth fixing" on a clean suite; no trigger on a red CI run or a request to write tests |
| `threat-model` | `claude plugin eval` | fires on a plan without a slash command, read-only; ASCII diagram with a trust boundary and a ranked table of at most 5 rows; finds guessable public links, an unsigned payment webhook and a replayed refund without re-reporting controls the plan states; LINDDUN findings on a home-sensor plan; no high threats on a sound design; no trigger on a code-level injection question |
| `postmortem` | `claude plugin eval` | fires on a blaming prompt and drops the names, a login, a hostname and a customer's address; Berlin chat times become UTC, failures counted from the log, several causes, owners `to decide`; a small bug gets half a page in the repo's own incident format; no file for a typo; refuses to fill in times, users, money and owners nobody knows; no trigger on "what if the provider goes down" or a red CI run |
| `sql-review` | `claude plugin eval` | fires on plain questions, read-only, never opens the live database file; finds an index with its range column first and shows the plan before and after on made-up rows, plus injection; proves that a SQLite rebuild empties a child table because the runner's transaction cancels `foreign_keys = OFF`; answers "database is locked" with `BEGIN IMMEDIATE`, not a longer timeout; Postgres index, `NOT NULL` and foreign key without long locks, marked as not run; no alarm over driver defaults or an indexed N+1 loop on a clean app; no trigger on a DynamoDB index question |
| `web-perf-review` | `claude plugin eval` | fires on plain questions, read-only, measures in real Chrome; traces a typing freeze to a loop that forces layout and shows before and after with the spread, without calling the bare local server's missing compression a fault; answers "compress the hero more?" with no, and finds the late `data-src` and an unused blocking script; calls a claimed 212 → 196 ms win noise after runs in turns; "nothing worth fixing" with numbers on a quick page; no trigger on a slow SQLite query |
| `reliability-review` | `claude plugin eval` | fires on a plain-language question, read-only, with a fix-and-proof table and source links; on a three-instance shop finds a payment call with no timeout, retries stacked at two layers, a charge with no idempotency key and a load balancer check that queries the database; on a two-person app finds a same-disk `cp` backup nobody restored and a job that hides its errors, without fleet-sized advice; no trigger on an SQS-to-Lambda question; no high findings on a clean app |
| `observability-review` | `claude plugin eval` | fires on "could we debug this in production", read-only, with three walks from symptom to cause and a fix-and-proof table with source links; finds bearer tokens in the log, a raw path and customer id as metric labels, a worker error with no order or cause, and a request id lost at the queue, without flagging a cache error that is recorded elsewhere; on a one-person app finds a job that logs success after a hidden error and an unrotated Docker log, with no metrics server or vendor; nothing worth fixing on a clean app; no trigger on "what happens when payments are down" or Lambda logger set-up |
| `api-design-review` | `claude plugin eval` | fires on "review my OpenAPI file" and "is this a breaking change", read-only, with three client calls and a fix-and-proof table with source links; on a new billing API finds a list with no paging, a payment that can charge twice, a declined card sent as 200, float money and a note that can't be cleared, without flagging camelCase or `/v1`; on a branch marks a rename, a new status and new paging as breaking for the installed app and two additions as safe; says a one-client app needs no version; nothing worth fixing on a clean spec; no trigger on "can one customer read another's invoices" or the API of a Python class |
| `static-preview` | `claude plugin eval` | runs the project's own preview command and gives the link; on a private repo says the link is public and asks before the first deploy; lists old previews and waits before deleting; no trigger on writing a PR description |
| `open-pr` | `claude plugin eval` | writes a one-sentence, diagram-first body; keeps a customer and a hostname from the branch's notes out of it and warns about the file; claims no tests it didn't run; pushes nothing when only text was asked for; no trigger on a code question |
| `split-pr` | `claude plugin eval` | fires without a slash command; plan cuts by concern (rename alone, tests with code) and slices along ticket files with the Jira key in branch names; waits for approval with no branch, commit, or push; no trigger on splitting a function |
| `handoff` | `handoff/run.py` | write a handoff, resume it in a fresh session, judge what survived |

For `claude plugin eval` suites, the recipe defaults to one run per case, no baseline arm,
a Sonnet judge for `llm` graders, and a local-only report. Flags you pass override those.
A case scoring below 1.0 makes the command exit 1.

The judge is Sonnet because Haiku (the CLI's default) failed correct answers: in a full
pass on 2026-10-15, seven cases failed on a Haiku `llm` verdict against an answer that met
the criteria, and all seven passed when rerun with Sonnet. Judge cost is about $0.001 a grader either way, next to
$0.15–0.60 for the run it grades.

`handoff` needs three sessions (writer, resumer, judge), which `claude plugin eval` can't
express, so it has its own runner. The recipe's quick default is the skill arm, 1 run, and
a Sonnet judge. See `handoff/README.md` for the full comparison and what its metrics mean.
Its scores have no pass bar. It exits 1 only if a run didn't complete.

Sweep results by month are in `sweeps/` (latest: `sweeps/2026-12.md`).

## Layout

- `<skill>/<NN-case>/case.yaml`: one case. Its `scaffold.sh`, if any, builds the workspace.
- `cli-ergonomics/fixtures/tabletools.sh`: the package cases 01, 03, and 04 start from.
- `site-launch/fixtures/site.sh <good|gaps|blank-card>`: a static blog in `public/`; `good`
  passes every automated check, the others break specific items.
- `static-preview/fixtures/repo.sh <ready|bare>`: a static site on a feature branch, with
  preview scripts (`ready`) or only a build (`bare`). `../scripts/eval-bin/wrangler` answers from
  `.git/eval-wrangler/`, so nothing reaches the network.
- `debug-ci/fixtures/`: `repo.sh` builds the repo every debug-ci case starts from. When given
  a fixture name, it copies that fixture's canned `gh` responses into the workspace's
  `.git/eval-gh/`.
- `../scripts/eval-bin/gh`: a stand-in `gh` the recipe puts first on `PATH`. It answers from
  `.git/eval-gh/`, or reports "not logged in" if that folder isn't there.
- `handoff/`: `run.py`, plus `fixtures/<name>/` (`setup.sh`, `transcript.md`,
  `fixture.json` with the facts and traps the judge grades against).

## Gotchas

- `file_exists` only sees files *created* during the run. Edits to existing files are
  invisible to it. To assert "not edited", check that the original content is still there
  with a regex on `{ source: file, path: ... }`.
- `file_exists` with `path: '**'` and `exists: false` fails in any scaffold that runs
  `git init`. A read-only `git status` rewrites `.git/index` through a lock file, so it
  counts as a new file. Assert "wrote nothing" with `tool_used` `Write`/`Edit` `max: 0`.
- Grade "it looked at X" by X's content in `target: trace`, not by `tool_used: Read`.
  Agents read with `cat`, `Grep`, or a subagent as often as with `Read`.
- Regex `target: files` matches the list of new paths, not their contents. To grep content,
  pin the filename in the prompt and use `target: { source: file, path: ... }`.
- `tool_used` defaults to `min: 1`. A "never call this" grader needs `min: 0` and `max: 0`.
- A grader that can only pass with the plugin installed (it greps the trace for the plugin's
  own checker output) takes `arm: with-only`. Without it, `--ablation with-without` scores it
  against the no-plugin arm and reports "the plugin exists" as lift. It changes nothing under
  the default `--ablation none`.
- Only `EVAL_*` keys are allowed in `execution.env`, which is why `PATH` comes from the recipe.
  Nothing else in the recipe's environment reaches the agent's Bash either.
- Inside the sandbox, HOME, TMPDIR, and (for read-only cases) the workspace are read-only;
  only `/tmp` is writable. The plugin's SessionStart hook links `skill-tree` and `handoff`
  into the sandbox's `~/.local/bin`, which is not on PATH. So `scripts/eval-bin/` carries
  `skill-tree` and `handoff` links and a `uv` stand-in that points `UV_CACHE_DIR` at `/tmp`.
  Without them every checker dies before printing, and each "checker ran" grader fails
  (7 cases on 2026-11-24).
- Full Chrome can't start in the sandbox (it needs a socket the sandbox blocks), and the real home is
  hidden. `web-perf-review/fixtures/chrome.sh` copies Playwright's `chrome-headless-shell` (about 290 MB)
  into the workspace, and `scripts/eval-bin/chrome-headless-shell` runs it. Get it once with
  `npx playwright install chromium`.
- A fixture script the agent runs must not write to the workspace: Bash sees it read-only, even
  when the case allows `Edit`/`Write`. Build under `/tmp` by explicit path. And make the script
  really do its job against a stand-in CLI: agents read scripts first, and rightly refuse one
  that only echoes a fixed link (static-preview/01 and 04).
- `claude plugin eval` refuses to run any case while the plugin tree holds a hard link, and uv
  hard-links `.venv` by default. `link-mode = "copy"` in `pyproject.toml` prevents it; a `.venv`
  made before that needs `rm -rf .venv && uv sync`.
- When an `llm` grader fails an answer that looks right, replay the saved message against the
  criteria, and against a copy with the finding cut out, before changing either. Ask for the
  finding, not for the code's own spelling of it (owasp-review/06).
- "Never run X" graders should match X in command position. A bare `fmt\.sh` also matches
  `cat fmt.sh` (debug-hooks/01).
- Check the fixture's premise against the docs. Claude Code runs a hook defined identically in
  two settings files once, so a "runs twice" case needs two different command strings.
- A "clean" control must really be clean. When a run flags something in one, check whether it is
  right before touching the skill: 10 records at 10s each in a 30s Lambda (serverless-review/04),
  a worker that couldn't record its result (threat-model/04).
- `--case` has no `[...]` classes either; a glob that matches nothing exits 1 without running.
- Negative-trigger cases only mean something for skills the model can invoke. A skill with
  `disable-model-invocation: true` can't fire from the Skill tool at all, so a
  `skill-not-fired` case on it always passes and proves nothing.
- A run that hits the usage limit scores 0 with an `error`, which looks like a failure in
  the summary table. Check the error before you read it as a skill regression. A full
  `just eval all` costs about one 5-hour window, so don't start it alongside other heavy work.
  On 2026-12-23 it used a fresh window up with 9 cases to go. Starting it a few minutes before
  a reset spreads it over two windows.
- The sandbox hides all of `evals/` from the agent's Bash, so it can't read graders. Anything
  the agent has to execute or read (the stand-in `gh`, its fixtures) must live elsewhere
  under the plugin root, or be copied into the workspace by the scaffold.
- Bash inside the sandbox needs `bubblewrap` and `socat` installed.
- The sandbox refuses to grant Bash if `~/.docker` contains a symlink (Docker Desktop on WSL
  creates these). For suites that need Bash, the recipe moves `~/.docker` to
  `~/.docker.eval-bak` for the run and restores it on exit, Ctrl-C, or termination. If a
  run is killed hard, the next run refuses to start until you move the backup back. Docker
  commands in other terminals see no config while a run is in progress.
- A slash-command prompt's skill expansion never appears in the trace (only system, assistant,
  and result events do), so "the skill loaded" can't be grepped from SKILL.md text. Grade
  what the skill makes happen instead.
- Regex graders are JavaScript regexes: no inline flags like `(?m)` (the grader throws).
  Use `flags: m`.
- The sandbox has no network. A CLI that fetches a dependency at run time (`uv run --with`)
  fails there; give it inputs that need only the stdlib (dynamodb-cost-audit/01 uses a
  JSON template for this reason).
- Skills with `disable-model-invocation: true` (repo-audit) can't trigger themselves.
  Their cases use the slash command as the prompt and check that the skill's first step
  ran, not that the skill fired.
- Fake secrets in a scaffold (repo-audit/04) need a `.gitleaksignore` fingerprint. The
  gitleaks hook only scans staged files, so prek passes on an unstaged file and the
  commit fails later.
- An `llm` grader over a long review (~3k chars) is flaky with one multi-part rubric: the
  same message passed when replayed by hand and failed 3/3 in the harness, even with a
  Sonnet judge. Give each seeded finding its own one-line PASS/FAIL grader instead
  (cli-ergonomics/02). And remove fixture bait: if a "clean" control file has any real
  wart, the agent will rightly flag it and a no-false-positives grader fails. Stub binaries
  count: an 8-byte `og.png` got flagged as a broken share image (site-launch/04).
- A judge that sees an optional alternative in the reply ("or a 3-PR version…") may grade
  the alternative. Start the rubric with "Judge only the main proposed plan" (split-pr/01).
- The agent can't write to `.git` in the sandbox (`git fetch` fails on `FETCH_HEAD`), so
  split-pr's build-and-push steps can't run there. Its cases stop at the plan.
- `--case` takes one glob, without braces. `--max-cost-usd` doesn't stop runs already in
  flight: a $0.01 cap on one case at `--runs 3` still spent $2.
