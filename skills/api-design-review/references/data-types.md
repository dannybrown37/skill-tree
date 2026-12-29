# Dates, money, ids, enums and nulls

Sources: [Zalando guidelines](https://opensource.zalando.com/restful-api-guidelines/) ·
[RFC 3339, dates](https://www.rfc-editor.org/rfc/rfc3339.html) ·
[RFC 8259, JSON](https://www.rfc-editor.org/rfc/rfc8259.html) · Stripe:
[currencies](https://docs.stripe.com/currencies), [enums](https://docs.stripe.com/api/enums) ·
[AIP-180](https://google.aip.dev/180), [AIP-122](https://google.aip.dev/122)

These are the hardest things to change after release: the type is in every client's code and database.

| Thing | Send | Trap |
| --- | --- | --- |
| A moment | `"2026-03-03T09:00:00Z"` | No zone: the RFC calls that [unacceptable](https://www.rfc-editor.org/rfc/rfc3339.html#section-4.4) between systems. A bare number: seconds or milliseconds? |
| A day | `"2026-03-03"` | Sent as midnight UTC, it becomes the day before in New York |
| A future local event | Local time plus zone name, `"Europe/Paris"` | Clock-change rules move; a stored UTC time then rings an hour off *(ours)* |
| A length of time | `timeout_seconds: 30`, or ISO 8601 `"PT30S"` | `timeout: 30` |
| Money | `{"amount": 1999, "currency": "EUR"}` | See below |
| An id | A string: `"ord_92"` | See below |
| A status | An open list of strings | See below |
| Nothing | One meaning for missing and `null` | See below |

## Money

- **Always with its currency**, in the same object.
- **Whole number in the smallest unit** (Stripe) or **an exact decimal** (Zalando). Both work. Name the
  unit in the docs; the smallest unit isn't always a hundredth: 500 JPY
  [is `500`](https://docs.stripe.com/currencies#zero-decimal).
- **A bare JSON number like `19.99`** becomes a binary fraction in most clients, and sums drift. Zalando
  allows it but tells clients never to parse it as a float; many can't avoid it. A decimal **string**
  removes the risk *(ours)*. In a new API with money that is added up: high. In a live API: leave it, and
  document it.

## Ids

- **Strings**, even if they are numbers today. Zalando and Google agree
  ([144](https://opensource.zalando.com/restful-api-guidelines/#144)). Whole numbers above
  [2^53 - 1](https://www.rfc-editor.org/rfc/rfc8259.html#section-6) lose digits in JavaScript.
- **Say they are opaque**, and how long they can get: clients
  [store them in fixed columns](https://google.aip.dev/180).
- Numbers that count up tell anyone how many orders you have. Whether they let someone read another
  customer's data is for `skill-tree:owasp-review`.

## Enums

- **Will the list grow?** Then say so in the docs, and tell clients to treat an unknown value as a named
  fallback. Stripe marks each enum [open or closed](https://docs.stripe.com/api/enums).
- An OpenAPI `enum` in a **reply** reads as closed, and generated clients may refuse a new value.
  Zalando uses [`examples`](https://opensource.zalando.com/restful-api-guidelines/#112) instead.
- **A boolean that will become a status**: `verified: true` has no room for "pending".
  [Stripe had to replace one](https://stripe.com/blog/api-versioning). Two booleans that can't both be
  true are one status.
- **On input**, refuse unknown values with a 400 that lists the allowed ones.

## Nulls and empty

- **Missing and `null` mean the same**, except in a merge patch
  ([123](https://opensource.zalando.com/restful-api-guidelines/#123)). If a client must tell them apart, use
  a named state instead.
- **Always send the field**, or always leave it out when empty; not a mix. Clients in typed languages need
  to know which *(ours)*.
- **An empty list is `[]`**, [not `null`](https://opensource.zalando.com/restful-api-guidelines/#124), and a
  boolean is never `null`.

## Prove it

Send the reply through a client in another language: parse it, write it back, compare. Try an id above
2^53, an amount of 0.1 added ten times, a time at 23:30 in New York, and a status that isn't in the docs.
