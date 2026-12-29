# Errors and docs

Sources: [RFC 9457, Problem Details](https://www.rfc-editor.org/rfc/rfc9457.html) ·
[OpenAPI 3.2.1](https://spec.openapis.org/oas/v3.2.1.html) ·
[Zalando guidelines](https://opensource.zalando.com/restful-api-guidelines/)

## One error shape

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json

{
  "type": "https://api.example.com/problems/slot-taken",
  "title": "That slot is already booked",
  "status": 409,
  "detail": "Room 4 is booked from 09:00 to 10:00 on 3 March.",
  "next_free": "2026-03-03T10:00:00Z"
}
```

- **`type` is what code checks.** Clients must use it as
  [the main identifier](https://www.rfc-editor.org/rfc/rfc9457.html#section-3.1.1), so once released it
  can't change. Prefer a full URL to a relative one.
- **`detail` is for people.** Clients
  [should not parse it](https://www.rfc-editor.org/rfc/rfc9457.html#section-3.1.4). Anything code needs
  (a field name, a limit, a time) gets its own member.
- **`status` must equal the real status.** Unknown members must be ignored, so adding one is safe.
- **Bad input names every bad field at once**, with a path and a stable code. One error per try means a
  form is sent five times *(ours)*.
- **No stack traces, SQL or host names**
  ([RFC 9457, section 5](https://www.rfc-editor.org/rfc/rfc9457.html#section-5)). Give a request id instead.

**The API already has its own shape?** Keep it. The RFC says it is
[not meant to replace](https://www.rfc-editor.org/rfc/rfc9457.html#section-4) existing formats. Ask of
any shape: is there a stable code, is it the same everywhere, and does the status match? Moving to
RFC 9457 for its own sake breaks clients for nothing.

**Look for the second shape.** Most APIs have one they didn't choose: the framework's validation error,
its default 404 and 405, the gateway's 413, 429 and 502, the login layer's 401. Trigger or read each.
A second shape from your own code or framework is a finding; one from the gateway belongs in the docs.

## Docs

The test: can someone make a correct first call by copying from the docs?

- **Every operation**: one example request, one reply, and the errors a client can act on. OpenAPI expects
  docs to cover success [and any known errors](https://spec.openapis.org/oas/v3.2.1.html#responses-object).
- **Examples must be true.** Check them against the schema and the code; a wrong example is worse than
  none, because people copy it.
- **Say what a schema can't**: default and largest page size, sort order, units, time zone, what `null`
  means, which enums may grow, rate limits, how long an idempotency key lasts.
- **`required` and nullable are promises.** A field marked required that is sometimes missing breaks
  generated clients.
- **`operationId`** becomes the method name in generated clients, so it must be
  [unique](https://spec.openapis.org/oas/v3.2.1.html#operation-object), and renaming one breaks their
  code, though nothing on the wire *(ours)*.
- **One source.** Generate the spec from the code, or test the code against the spec. Two hand-kept
  copies drift *(ours)*.

For an API with one client in the same repo, shared types or a few lines in the README can be enough.

## Prove it

Send one bad body, one unknown path and one wrong method. All three replies should have the same shape,
and the status in the header should match the body.
