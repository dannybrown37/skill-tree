---
name: api-design-review
description: "Review an HTTP API from its clients' side, before or after it has users — \"review this API\", \"is this a breaking change\", \"what should this endpoint return\", \"review my OpenAPI file\", \"how do we version this\". Writes the 3 most common client calls and shows where they hurt; for a change, marks each difference breaking, risky or safe, with the client that would break. Covers resources and names, methods and status codes, one error shape (RFC 9457), paging and filters, partial updates, idempotency keys, long jobs, dates, money, ids, enums and nulls, caching, ETags and lost updates, versions, and docs with examples. Keeps the API's own style and says when a rule is taste. Returns a short ranked table: problem, file:line, why it matters, smallest fix, how to prove it. Read-only. Not API security (owasp-review), interfaces inside code (codebase-design), a full change proposal (design-doc), retiring an API (deprecation-plan), failure under load (reliability-review), GraphQL or gRPC."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash
---

# API Design Review

Can someone who has only the docs use this API correctly, and will their code still work after the
next release? Read it as that client. Read-only: report, don't edit, unless the user asks for the
fixes afterwards.

Rules in `references/` link the page they came from, or say *(ours)*;
[sources](references/sources.md) lists what was read and where the sources disagree. Cite those
links, never a guessed one.

**HTTP APIs only.** For GraphQL or gRPC, say so and stop. Webhook bodies you send count as responses.

## How it pairs with other skills

| | Owns |
| --- | --- |
| **api-design-review** (this) | What clients see: shapes, codes, meaning, and what a change does to them |
| `skill-tree:owasp-review` | Who may call it and what they can reach |
| `skill-tree:reliability-review` | Timeouts, retries and overload behind the endpoint |
| `skill-tree:deprecation-plan` | Finding every user of an old version and removing it |
| `skill-tree:design-doc` | Writing up a new API's options for a team to choose from |

A missing login check you notice on the way gets one line under "Handed off", not a row.

## 1. Who are the clients?

This decides how strict to be. State the answer and the evidence in one line.

| Clients | Looks like | Breaking a client costs | Don't ask for |
| --- | --- | --- | --- |
| **Yours** | One web app in the same repo, deployed together | One commit | Versions, deprecation headers, problem types, cursors for small lists |
| **Known** | Mobile apps, other teams, a few partners | A message and a wait. Installed apps can't be recalled | A version per change |
| **Unknown** | Public docs, keys anyone can get | You can't reach them, so it stays broken | -- |

Released already? If nobody has used it yet, say so: every fix is still cheap, and shape mistakes
that can never be undone (paging, ids, money) come first.

Then find **the API's own style**: naming case, error body, paging, dates, how it versions. Read three
endpoints, not one. New work follows that style, even where a guide disagrees.

## 2. Find the real contract

Read the OpenAPI file **and** the code behind it, or whichever exists. Where they differ, clients
depend on what the server really does; the wrong document is a finding.

```bash
rg -n --hidden -g '!.git' -g '*.{yaml,yml,json}' '^\s*"?(openapi|swagger)"?\s*:' .
rg -n --hidden -g '!.git' '@(app|router|bp|api|blueprint)\.(get|post|put|patch|delete|route)|\b(app|router|server)\.(get|post|put|patch|delete)\(' .
rg -n --hidden -g '!.git' 'fetch\(|axios|requests\.(get|post|put|patch|delete)|httpx|createClient' .
```

Without `rg`, use the Grep tool or `grep -rnE`. The last search finds clients in the repo: read how they
use the response. Check what the framework adds by itself (validation errors, 404 and 405 bodies).

For a change, get both sides: `git diff "$(git merge-base main HEAD)"` also shows uncommitted edits; add new
files from `git status --short`. Look past the schema: defaults, limits, order, validation and codes too.

## 3. Read it as a client

This is the heart of the review; do it before opening any checklist.

Write the **3 most common calls** as code a client developer would write, using only the documents:
usually read a list to the end, create something, and change something. Use the app's real paths. For
each one, ask:

1. **Can I write it?** What did I have to guess or look up in the server code?
2. **What if the reply never arrives?** Can I send it again, or do I buy it twice?
3. **What if it says no?** Can my code tell "fix the input" from "try later" without reading a sentence?
4. **What if it grows?** 10,000 rows, a new status value, two people editing at once.

Where the code has to guess, parse text, or lose data is a finding.

## 4. For a change: list every difference

One row for each difference a client can see, then a verdict:

- **Breaking**: a client that followed the docs stops working or gets a wrong result.
- **Risky**: only a client that leaned on something not promised breaks, or it depends on how it was
  written. Name that client.
- **Safe**: no correct client notices.

**Name the client that breaks**: the line in the repo, or the code someone would plausibly write. Can't
name one? It isn't breaking. Use the table in [changes-and-versions](references/changes-and-versions.md).
Offer the additive way (new field beside the old one, new optional parameter) before a new version.

## 5. Check the rest

Open the reference for each area the API has:

| Ask | Reference |
| --- | --- |
| Do names, methods and status codes mean what clients expect? How is a long job reported? | [resources-and-methods](references/resources-and-methods.md) |
| One error shape? Do the docs show a real call, reply and error? | [errors-and-docs](references/errors-and-docs.md) |
| Can a client read a whole list, once each, in a known order? | [lists](references/lists.md) |
| Safe to retry? Can a partial update clear a field? Do two editors overwrite each other? Caching? | [writes-and-caching](references/writes-and-caching.md) |
| Could a date, amount, id, enum or null be read wrongly? | [data-types](references/data-types.md) |
| Does this break anyone? Do we need a version? | [changes-and-versions](references/changes-and-versions.md) |

## 6. Try to break each finding

- **Name the call that goes wrong**, and what the client gets. "Not RESTful" is not a finding.
- **Look for what already covers it**: a framework default, a gateway, a shared error handler, a unique
  key in the database, a sentence in the docs. If covered, drop it.
- **Is it taste?** Plural or singular, camelCase or snake_case, 400 or 422, `/v1` or a header: the guides
  disagree. Report only a mix within one API, and mark the row **taste**. Never above low.
- **Would the fix break today's clients?** Then the fix is the additive one, or "leave it".
- **Quote the line.** For something absent, say where you looked. Real client usage is rarely in the
  repo: put it in Questions.

## 7. Report

Start with clients, evidence and the first fix. Then the three calls, each with a verdict. Then one
table, worst first: at most **8 rows** for a review, or **every difference** for a change. Use this
shape even when the question is conversational.

```markdown
**Clients:** Known (iOS app and two partners, `README.md:9`). **Fix first:** #1.

**Calls**
1. Create a booking: `POST /bookings {...}` → reply lost → send again → ✗ **two bookings** (#1)
2. Read all rooms: `GET /rooms?cursor=...` until `next_cursor` is absent → ✓ **works**

| # | Sev | Problem | Where | Why it matters | Smallest fix | How to prove it |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | high | A repeated create books twice | `api.yaml:41` `POST /bookings` | A phone that loses signal has to guess ([why](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2)) | Accept `Idempotency-Key`; same key returns the first booking | Send the same request twice with one key: one booking, same id |
```

For a change, the columns are `# | Verdict | Change | Where | Client that breaks | Compatible way | How to
prove it`. Open with the answer: "Yes, this breaks clients: #1 and #2."

- **high**: clients lose data, act twice, get wrong results, or stop working; or a shape that can't be
  fixed once released.
- **medium**: clients can cope, but only by guessing, parsing text or reading the server code.
- **low**: taste and polish. Leave it out if the table is full.
- **How to prove it** is one request on a test copy and the reply to expect. Never run it against a live
  system during the review.

Then one line each, only where there is something to say: **Already good** (with `file:line`),
**Questions**, **Not worth it for these clients** (and why), **Handed off**.

For a narrow question ("what should this return?"), answer first with the example request and reply,
then only the rows that matter. If the three calls work and nothing breaks, say **"nothing worth
fixing"** and show the calls as the evidence. Don't fill the table.
