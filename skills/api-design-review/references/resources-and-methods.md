# Resources, methods, status codes and long jobs

Sources: [RFC 9110, HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) ·
[AIP-122 names](https://google.aip.dev/122), [AIP-136 custom methods](https://google.aip.dev/136),
[AIP-151 long-running operations](https://google.aip.dev/151) ·
[Zalando guidelines](https://opensource.zalando.com/restful-api-guidelines/) ·
[Azure guidelines](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md)

## Names

- **Things, not actions**, in the path: `/orders/{id}`, with the method as the verb
  ([Zalando 141](https://opensource.zalando.com/restful-api-guidelines/#141)).
- **Actions that don't fit** are fine as a `POST`: `/orders/{id}/cancel`, or a thing such as
  `/orders/{id}/cancellations`. Google warns against
  [contorting things](https://google.aip.dev/136) to make standard methods sort of work. Which form: taste.
- **One word for one thing.** `customer_id` here and `userId` there means a client maps them by hand.
- **Database and team names** in a path leak something you will want to change *(ours)*.
- **Nesting**: `/orders/{id}/items` when items only exist inside an order. If the thing has its own id,
  let clients fetch it directly *(ours)*.
- Case, plurals, trailing words: taste. Only a mix is worth a row.

## Methods

| Method | Promise to clients | Common break |
| --- | --- | --- |
| GET | [Safe](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.1): read-only, so crawlers and prefetchers may call it | `GET /unsubscribe?id=1` changes data |
| PUT | [Idempotent](https://www.rfc-editor.org/rfc/rfc9110.html#section-9.2.2): the body replaces the whole thing | Missing fields are silently kept, or silently wiped |
| DELETE | Idempotent: a second call has the same effect, though the reply may differ | Second call returns 500 |
| PATCH | Changes part. [Not idempotent by itself](https://www.rfc-editor.org/rfc/rfc5789.html#section-2) | No stated format; see [partial updates](writes-and-caching.md#partial-updates) |
| POST | No promise. Clients should not retry it by themselves | No safe way to retry a create |

A long or private search as `POST /searches` is fine; say in the docs that it changes nothing *(ours)*.

## Status codes

Generic code (retry layers, caches, monitoring) reads only the code, so the class has to be right.

| Situation | Code | Note |
| --- | --- | --- |
| Created | [201](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.2) | With the new thing, or its URL in `Location` |
| Accepted, not done | [202](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.3.3) | Point to where the status is |
| Done, nothing to say | 204 | A body can't be added later without a new code; 200 with an object can grow |
| Bad input | 400 or 422 | Guides disagree. Keep the one the API uses |
| Not logged in | [401](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.2) | Must send `WWW-Authenticate` |
| Logged in, not allowed | [403](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.4) | 404 is allowed, to hide that it exists |
| Clashes with current state | [409](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.10) | Say what clashes |
| `If-Match` didn't match | [412](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.13) | Read again, then retry |
| Too many requests | [429](https://www.rfc-editor.org/rfc/rfc6585.html#section-4) | Add `Retry-After` |
| Our fault | 5xx | Never for bad input: clients will retry it |

- **200 with `"success": false`** is a high finding when clients or tools act on the code: every one of
  them counts a failure as a success.
- **An empty list is 200 with `[]`**, not 404 *(ours)*.
- 404 or 204 on a second DELETE: taste. Azure wants 204; the RFC allows either.

## Long jobs

Google's rule of thumb is about [10 seconds](https://google.aip.dev/151): past that, don't hold the
request open. Two shapes work; pick the one the API already has:

```http
POST /exports                       GET /exports/ex_81
202 Accepted                        200 OK
Location: /exports/ex_81            {"id": "ex_81", "status": "failed",
{"id": "ex_81", "status": "queued"}  "error": {"type": "...", "title": "..."}}
```

- **A status URL** the client can poll. The RFC says a 202 reply should point to one. Zalando prefers
  [201 and a job resource](https://opensource.zalando.com/restful-api-guidelines/#253): also fine.
- **An end for every job**: a named finished state *and* a named failed state, with the same error shape
  as everywhere else.
- **How often to poll**: `Retry-After`, or a line in the docs *(ours)*.
- **Starting twice** is the same problem as any create: see
  [safe retries](writes-and-caching.md#safe-retries).
- **How long the result is kept** *(ours)*.
