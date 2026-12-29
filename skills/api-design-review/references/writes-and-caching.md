# Retries, partial updates, lost updates and caching

Sources: [RFC 9110](https://www.rfc-editor.org/rfc/rfc9110.html) ·
[RFC 9111, HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html) ·
[RFC 5789, PATCH](https://www.rfc-editor.org/rfc/rfc5789.html) ·
[RFC 7396, JSON Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html) ·
[Stripe, idempotent requests](https://docs.stripe.com/api/idempotent_requests) ·
[Idempotency-Key draft](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/)

## Safe retries

A reply gets lost. The client can't tell "never arrived" from "done, but I didn't hear". For a POST that
creates or charges, it needs a safe way to ask again. Three ways, cheapest first
([compared by Zalando](https://opensource.zalando.com/restful-api-guidelines/#229)):

| Way | Fits |
| --- | --- |
| **Client picks the id**: `PUT /orders/{uuid}` | New APIs. Idempotent with no extra storage |
| **A natural unique key** in the body (`cart_id`) with a unique rule in the database | One thing per other thing. A repeat gives 409, or the first result |
| **`Idempotency-Key` header** | Money, messages, anything that calls another system |

For a key, check all of these:

- **Saved with the work**, in one transaction or before the outside call. A check followed by an insert
  lets two requests at once both through *(ours)*.
- **Same key, same body**: return the first result. **Same key, other body**: refuse. Stripe returns an
  error; the draft says 422.
- **Same key, first still running**: refuse and let the client wait; the draft says 409.
- **Per customer**, so two customers' keys can't meet *(ours)*.
- **How long it lasts** is in the docs. Stripe keeps v1 keys at least 24 hours.

The header is still an IETF **draft**, not a standard. The name is common, so use it anyway. How the
server behind it retries belongs to `skill-tree:reliability-review`.

Not worth it when a double is harmless or easily seen and deleted, such as a personal to-do list.

## Partial updates

Ask one question: how does a client **clear** a field, and how does it **leave it alone**?

| Body | JSON Merge Patch means |
| --- | --- |
| `{"note": "hi"}` | Set `note`, leave the rest |
| `{"note": null}` | [Remove `note`](https://www.rfc-editor.org/rfc/rfc7396.html#section-1) |
| `{}` | Change nothing |
| `{"tags": ["a"]}` | Replace the whole list; one entry [can't be patched](https://www.rfc-editor.org/rfc/rfc7396.html#section-2) |

- **Pick one format and name it** in `Content-Type: application/merge-patch+json` or in the docs. Plain
  `application/json` with these rules written down works too; changing it later is churn.
- **The usual bug**: the handler can't tell a missing field from `null` (`if body.note:`,
  `body.get("note")`, `COALESCE(?, note)`). Clients then can't clear a field, or clear it by accident.
- **All or nothing**: a PATCH must be applied
  [as a whole](https://www.rfc-editor.org/rfc/rfc5789.html#section-2) or not at all.
- **PUT that merges** is a PATCH with the wrong name. PUT that wipes missing fields is correct, but then
  an old client erases a field added after it was written. Google
  [strongly discourages](https://google.aip.dev/134) full-replace-only updates for that reason.
- **Read-only fields sent back** (`id`, `created_at`): ignore them if unchanged, so read-change-write
  works *(ours)*. Say which you do.

## Lost updates

Two people open the same record; the second save silently undoes the first. It matters when a write sends
the **whole** record, or when the new value was worked out from the old one.

```http
GET /articles/7        →  ETag: "v12"
PUT /articles/7            If-Match: "v12"   →  200, or 412 if someone saved first
```

- [`If-Match`](https://www.rfc-editor.org/rfc/rfc9110.html#section-13.1.1) exists for exactly this. A
  `version` field in the body does the same job *(ours: fine if the API already does it)*.
- **The check and the write are one step**: `UPDATE ... WHERE id = ? AND version = ?`, then look at the row
  count. Reading first and comparing in code leaves a gap *(ours)*.
- **Making it required** later breaks clients. Accept it as optional first; to require it, answer
  [428](https://www.rfc-editor.org/rfc/rfc6585.html#section-3).
- A PATCH of one field that nobody computes from is fine without it. Counters want an "add 1" call.

## Caching

- **Say something.** With no `Cache-Control`, a cache
  [may guess](https://www.rfc-editor.org/rfc/rfc9111.html#section-4.2.2) how long to keep some replies.
- **Private data**: `private` or `no-store`. A shared cache won't reuse a reply to a request with
  `Authorization` [unless the reply allows it](https://www.rfc-editor.org/rfc/rfc9111.html#section-3.5);
  `public` and `s-maxage` do. Cookie logins don't get that protection, so there it matters more *(ours)*.
- **Reply depends on a header** (language, version): list it in `Vary`.
- **`ETag` with `If-None-Match`** gives a 304 and saves the body. Worth it for replies that are large, read
  often and rarely changed. Otherwise leave it out.

## Prove it

- Retry: send the same create twice **at the same time** with one key. One row, same id in both replies.
- Partial: set a field, PATCH `{}`, read; PATCH `null`, read. Kept, then cleared.
- Lost update: read twice, save twice. The second save gets a 412, and the first one is still there.
