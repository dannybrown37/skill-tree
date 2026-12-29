# Changes and versions

Sources: [AIP-180, compatibility](https://google.aip.dev/180), [AIP-185, versions](https://google.aip.dev/185) ·
[Zalando 107, compatible extensions](https://opensource.zalando.com/restful-api-guidelines/#107) ·
[Stripe, API versioning](https://stripe.com/blog/api-versioning) ·
[RFC 9745, Deprecation](https://www.rfc-editor.org/rfc/rfc9745.html) ·
[RFC 8594, Sunset](https://www.rfc-editor.org/rfc/rfc8594.html)

## What breaks clients

The direction matters: what's safe in a reply can break a request, and the reverse.

| Change | Verdict | The client that breaks |
| --- | --- | --- |
| Remove or rename a field in a reply | **Breaking** | Anyone who reads it |
| Change a type, unit or format (`12` → `"12"`, dollars → cents, IPv4 → IPv6) | **Breaking** | Typed clients crash; others compute a wrong number |
| Same field, new meaning | **Breaking** | Nothing crashes. The worst kind |
| A reply field that was always there can now be missing or `null` | **Breaking** | `order.customer.name` |
| New required field or parameter in a request | **Breaking** | Every existing caller |
| Stricter validation, a lower limit | **Breaking** | Whoever sends what used to be allowed |
| Add paging to a list that returned everything; lower the default page size when clients don't page | **Breaking** | Reads one reply, [thinks it has everything](https://google.aip.dev/158#backwards-compatibility) |
| Change a default (sort order, filter, value) | **Breaking** | [Anyone who didn't send it](https://google.aip.dev/180) |
| Status code or error `type` changes | **Breaking** if documented, else **risky** | `if (status === 409)` |
| New value in a reply enum | **Breaking** if the list was closed, **safe** if documented as open, else **risky** | A `switch` with no default; a generated enum type |
| Lower the default page size when clients do page | **Risky** | Whoever stops at a short page |
| Longer strings or ids | **Risky** | [A fixed-width column](https://google.aip.dev/180) |
| Reject unknown fields that were ignored | **Risky** | Whoever sends a typo today |
| New optional field in a reply | **Safe** | Only a client that refuses unknown fields; documented clients must not |
| New optional request field, default = old behaviour | **Safe** | -- |
| New endpoint; new value accepted in a request | **Safe** | -- |
| Required request field becomes optional | **Safe** | -- |

Google allows adding enum values to replies with caution; Zalando calls it incompatible. We decide by what
the docs promised. **Look at the clients you can see**: a strict parser in the repo turns "safe" into
"breaking", whatever the table says.

## Change it without breaking it

| You want to | Do |
| --- | --- |
| Rename a field | Send both, with the same value. Mark the old one deprecated |
| Change a type or unit | New name that says so: `amount_cents` beside `amount` |
| Require a new input | Optional, with a default that matches today |
| Add paging | Page only when `limit` is sent, or on a new endpoint |
| Tighten a rule | Count who breaks it first, warn them, then switch |

When a request can carry both the old and new field, say
[which wins](https://google.aip.dev/180) if they differ.

**With clients deployed together with the server**, just change both. But a browser tab or a phone app
keeps old code for hours or months: make the server accept both during the switch *(ours)*.

## Do you need a version?

Usually not yet. Both Zalando and Stripe say to avoid breaking changes first. A version means running,
testing and documenting two APIs until the last client moves.

| Clients | Do |
| --- | --- |
| **Yours**, deployed together | No version |
| **Known** | Add, don't change. If you must break, a new endpoint or a `v2` of that one thing |
| **Unknown** | Leave room from day one, and write down what you consider breaking |

**Where it goes** is taste, and the big guides contradict each other:

| Style | Who | Cost |
| --- | --- | --- |
| `/v1/orders` | Google | Easy to see and route. Moving is all or nothing |
| Date, fixed per account, header to override | Stripe | Small steps. Needs a conversion layer for each change |
| Required `?api-version=2026-03-01` | Azure | Always explicit, on every call |
| Media type, `;version=2` | Zalando, which forbids paths | Per resource. Harder to try by hand |

**Keep what the API has.** For a new one with outside clients, use `/v1` *(ours: the least to explain)*, and
plan never to need `/v2`. Without a version in a request, the server must do the **old** thing or refuse;
never "latest" *(ours)*.

## Announcing the end

```http
Deprecation: @1772323200
Sunset: Tue, 01 Sep 2026 00:00:00 GMT
Link: <https://api.example.com/docs/move-to-v2>; rel="deprecation"; type="text/html"
```

- `Deprecation` is [a date with `@`](https://www.rfc-editor.org/rfc/rfc9745.html#section-2.1), not `true`
  (an older draft's form that is still copied around). `Sunset` is an ordinary HTTP date, and
  [must not be earlier](https://www.rfc-editor.org/rfc/rfc9745.html#section-4).
- Mark it `deprecated: true` in the OpenAPI file too. Almost nobody reads headers, so also tell people
  directly *(ours)*.
- Who still uses it, how long to wait and when to delete: `skill-tree:deprecation-plan`.

## Prove it

Run the **old** client, or its recorded requests, against the new server. For a schema, compare the old
spec with real new replies. For each breaking row, one request and both replies side by side.
