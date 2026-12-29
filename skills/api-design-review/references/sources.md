# Sources

Read in December 2026. Quote and link these; check a page again before relying on a number from it.
Rules marked *(ours)* are our own judgement and have no source.

## Main sources

| Source | Used for | Limits |
| --- | --- | --- |
| [RFC 9110, HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html) (2022) | Methods, status codes, `If-Match` | Read in part: the linked sections. Says what codes mean, not how to shape an API |
| [RFC 9457, Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html) (2023) | Error shape. Replaces RFC 7807 | Optional: it doesn't replace a format you have |
| [RFC 5789, PATCH](https://www.rfc-editor.org/rfc/rfc5789.html), [RFC 7396, Merge Patch](https://www.rfc-editor.org/rfc/rfc7396.html) | Partial updates | Merge patch can't edit list entries or store `null` |
| [RFC 9745, Deprecation](https://www.rfc-editor.org/rfc/rfc9745.html) (2025), [RFC 8594, Sunset](https://www.rfc-editor.org/rfc/rfc8594.html) (2019) | Announcing the end | Hints only. RFC 8594 is Informational |
| [Google AIPs](https://google.aip.dev/general) | Paging, compatibility, long jobs, versions | Written for gRPC first; we take the ideas, not the field names |
| [Zalando RESTful API Guidelines](https://opensource.zalando.com/restful-api-guidelines/) | Data types, compatible changes, retries | One company's house rules |
| [Azure REST API Guidelines](https://github.com/microsoft/api-guidelines/blob/vNext/azure/Guidelines.md) | Status codes, versions, long jobs | Read in part. Microsoft's general REST guidelines are [deprecated](https://github.com/microsoft/api-guidelines/blob/vNext/Guidelines.md) and point here |
| [OpenAPI 3.2.1](https://spec.openapis.org/oas/v3.2.1.html) | What a spec must state | Read in part: operations and responses |
| Stripe: [versioning](https://stripe.com/blog/api-versioning) (2017), [idempotency](https://docs.stripe.com/api/idempotent_requests), [enums](https://docs.stripe.com/api/enums), [currencies](https://docs.stripe.com/currencies) | A large public API in practice | One company; its v1 and v2 differ |
| [Idempotency-Key header](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/), draft 07 | Codes for a missing, reused or running key | An unfinished draft that may change |

Read in part, for the linked rule only: RFC 9111 (caching), RFC 6585 (428 and 429), RFC 8259 (JSON
numbers), RFC 3339 (dates).

## Where they disagree

| Question | They say | We follow |
| --- | --- | --- |
| Where does the version go? | Google: `/v1`. Zalando: never the path, use the media type. Azure: a required date parameter. Stripe: a date fixed per account | **What the API has.** New, with outside clients: `/v1` |
| New value in a reply enum? | Google: allowed, with caution. Stripe: fine if marked open. Zalando: incompatible | **What the docs promised.** Not stated: risky |
| 400 or 422? | The RFC defines 422 and the idempotency draft uses it. Zalando: don't use 422 | **What the API has** |
| Money? | Stripe: whole number in the smallest unit. Zalando: decimal number, never parsed as a float | **Either, not a bare fraction** in a new API |
| `type` in an error? | The RFC: a full URL that opens docs. Zalando: a relative path that opens nothing | **The RFC** for new APIs |
| `Deprecation: true`? | RFC 9745: only a date. Zalando's text still allows `true` as well | **The RFC** |
| Verbs in the path? | Zalando: never. Google and Azure: `:cancel` for what doesn't fit | **Google.** Prefer things, allow an action |
| Unknown fields in a request? | Zalando: refuse with 400. Many frameworks ignore them | **Refuse in a new API**; don't switch in a live one |
