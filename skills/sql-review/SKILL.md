---
name: sql-review
description: "Review SQL tables, queries and live schema changes, with SQLite in depth and Postgres second — \"review this schema\", \"why is this query slow\", \"do I need an index\", \"is this migration safe\", \"database is locked\", \"SQLite review\". Covers keys, types, constraints and NULLs; index column order, covering, partial and unused indexes; reading query plans; N+1 queries; paging; transactions and isolation; changing a live table with a way back; and SQLite's WAL, busy timeout, single writer, foreign keys, STRICT, ALTER TABLE limits, FTS5 and safe copies. Proves each point on a made-up database with a before-and-after query plan, and never opens your real one. Returns a short ranked table: problem, file:line, why it matters, smallest fix, how to prove it. Read-only. MySQL is out of scope. Not DynamoDB (dynamodb-modeling, dynamodb-migrations), a wide security review (owasp-review), or backup and outage planning (reliability-review)."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash
---

# SQL Review

Find what will lose data, block the app or get slow, prove it on a throwaway database, and give
the smallest fix. Read-only: report, don't edit, unless the user asks for the fixes afterwards.

Rules in `references/` link the page they come from. Cite those links, never a guessed one.
[Sources](references/sources.md) says where they disagree and which one we follow.

## Never touch the real database

- **Don't open a database you find**, not even to read it, and don't copy one to work on. That
  covers `*.db` and `*.sqlite` files, connection strings and `.env` URLs, dev copies included.
  Opening a WAL database can create or remove files next to it, a raw read can
  [drop the app's locks](https://sqlite.org/howtocorrupt.html), and its rows are private.
- Work from the schema, migrations and queries in the repo, on made-up rows in memory or under
  `/tmp`. Don't run the project's own migration command: its default target may be real.
- Need a fact only the real one has (row count, version, the plan in use)? Put the exact read-only
  statement under Questions for the user to run.

## 1. Find the engine, the version and the size

Read the dependency manifest, the connection code, the schema or migrations, and the queries. State
engine, version, driver, rough row counts and who writes at the same time, with the evidence.

- **MySQL or MariaDB**: say it is out of scope and stop. Don't stretch these rules to fit.
- **DynamoDB**: use `skill-tree:dynamodb-modeling` or `skill-tree:dynamodb-migrations`.
- **Unknown size**: say what you assume, and at what row count each finding starts to matter.

Size decides what is worth saying. A table that stays at 500 rows needs no index for speed. One
process with one connection has no lock problem. Data-loss findings count at every size.

## 2. Read only what the question needs

| The question or code is about | Open |
| --- | --- |
| Tables, keys, types, constraints, NULLs | [schema](references/schema.md) |
| A slow query, an index, a plan, N+1, paging | [queries-and-indexes](references/queries-and-indexes.md) |
| SQLite: locked, WAL, settings, foreign keys, FTS5, copies, network drives | [sqlite](references/sqlite.md) |
| SQLite: changing a table that has data | [sqlite-changes](references/sqlite-changes.md) |
| Postgres: any schema change, locks, isolation | [postgres](references/postgres.md) |

A full review opens all that fit the engine. Then follow the data: each write path from the code to
the commit, and each hot read from the code to the index it uses.

If user input is joined into SQL text, report it here as high with bound parameters as the fix. One
row is enough; send a wider look to `skill-tree:owasp-review`.

## 3. Prove it

Follow [prove-it](references/prove-it.md): the repo's schema, made-up rows in realistic numbers and
proportions, the plan before, the change, the plan after.

- **Speed**: show both plans and both timings. If the plan doesn't change, drop the finding.
- **Locks and lost data**: a short two-connection script that shows the failure, then the fix.
- **A migration**: run it on a filled copy of the old schema. Compare row counts in *every* table,
  the indexes and the triggers before and after.
- **Postgres**: only on a throwaway server you start yourself. If there is none, say
  "not run, from the docs" beside the finding. Never show a plan you didn't get.

## 4. Try to break each finding

Drop the row if any of these is true:

- A driver, framework or wrapper already handles it. Defaults differ:
  [check the table](references/sqlite.md#driver-defaults) before saying foreign keys are off or that
  there is no busy timeout.
- Another index already serves the query, or a `UNIQUE` or primary key made one.
- The table is small and will stay small.
- The query returns most of the table. Then a scan is the right plan.
- The new index costs more on writes than it saves on reads.
- The code around it makes the case impossible: one writer, a short script, a rebuildable cache.

## 5. Report

Answer the question first, in one or two lines. Then one table, at most **8 rows**, ranked by harm ×
how likely. Use it even when the question is conversational.

```markdown
**SQLite 3.45 through better-sqlite3, ~300k orders, one process.** Yes, you need an index: #1.

| # | Sev | Problem | Where | Why it matters | Smallest fix | How to prove it |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | medium | The order list reads the whole table, then sorts it | `src/orders.js:12` | 31 ms a call, and it grows with every order | `CREATE INDEX orders_customer_created ON orders(customer_id, created_at)` ([why](https://sqlite.org/queryplanner.html)) | `SCAN orders` + `USE TEMP B-TREE` becomes `SEARCH orders USING INDEX` (31 → 0.03 ms on 300k made-up rows) |
```

- **high**: loses, corrupts or leaks data, or stops the app while a change runs.
- **medium**: errors under normal load, or slow enough for users to notice.
- **low**: will hurt later. Leave it out if the table is full.

Below the table, only what applies:

- **Proof**: the plans or script output, before and after, trimmed. Say the rows were made up.
- **Safe order**, for a change to live data: numbered steps, each with its way back, and the step
  after which there is none.
- **Already sound**: what you checked and found right, with `file:line`.
- **Questions**: facts only the real database has, with the statement that answers each.
- **Not worth it at this size**, and **Handed off**, one line each.

If nothing is wrong, say "nothing worth fixing", list what you checked, and leave the table out.
