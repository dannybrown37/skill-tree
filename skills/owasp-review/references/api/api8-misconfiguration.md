# API8:2023 Security Misconfiguration

[owasp.org/API-Security/editions/2023/en/0xa8-security-misconfiguration](https://owasp.org/API-Security/editions/2023/en/0xa8-security-misconfiguration/)
· CWE-16 configuration, CWE-209 error message with sensitive information, CWE-319 cleartext
transmission, CWE-444 request smuggling, CWE-942 permissive cross-domain policy.
· Was API7:2019. 2025 home: **A02** (stack traces: **A10**; missing TLS: **A04**). Shared
code: [../a02-security-misconfiguration.md](../a02-security-misconfiguration.md).

Anything in the stack set up wrong: cloud permissions, debug features left on, CORS, missing
TLS, missing cache and security headers, verbose errors, verbs nobody meant to expose.

## Read for

OWASP's list, as API code questions:

- **Cloud permissions** on what the API touches: IAM roles, bucket policies, queue policies
  (the 2025 A01/A02 references cover these in depth).
- **Unnecessary features.** Debug mode, the Werkzeug debugger, verbose request logging,
  HTTP methods nobody uses (`ANY`, `HEAD`/`OPTIONS` handlers doing work, `TRACE`).
- **CORS.** For browser-called APIs: an explicit origin list. A wildcard or reflected origin
  together with credentials is the bug. Server-to-server APIs need no CORS at all.
- **Security and cache headers.** Authenticated JSON responses without
  `Cache-Control: no-store` get cached by browsers and shared caches (OWASP scenario #2:
  private DMs in the browser cache). `Strict-Transport-Security`, `X-Content-Type-Options`.
- **TLS everywhere**, internal hops included, with a current policy (TLS 1.2+).
- **Error bodies.** Stack traces, SQL errors, framework debug pages, or `str(e)` sent back.
  OWASP: define and enforce response schemas *including error responses*.
- **Content types.** Accept only the formats the endpoint needs; an XML parser that resolves
  entities on a JSON API is XXE waiting for a `Content-Type` switch.
- **Logging libraries that interpret input** (OWASP scenario #1 is Log4Shell via an
  `X-Api-Version` header).

## Grep for

Checker rules: `CORS-WILDCARD`, `DEBUG-ENABLED`, `ERROR-DETAIL-LEAK`, `COOKIE-FLAGS`,
`XXE-PARSER`, `IAM-*`, `S3-PUBLIC`, `ENCRYPTION-DISABLED`, `IMDSV1-ALLOWED`. By hand:

```bash
rg -n 'Cache-Control|no-store|helmet\(|secureHeaders|SecurityHeaders|Strict-Transport-Security'
rg -n 'allow_credentials|credentials:\s*true|AllowCredentials' 
rg -n 'detail=str\(|"error":\s*str\(|message:\s*(err|e|error)\.message|res\.status\(500\)\.(json|send)\((err|e|error)\)'
rg -n 'SecurityPolicy|MinimumProtocolVersion|TLS_1_0|TLSv1(_2016)?\b'
```

## Bad / good

```python
# bad (Flask): every error sent back verbatim; no cache control on private data
@app.errorhandler(Exception)
def on_error(e):
    return {'error': str(e), 'type': type(e).__name__}, 500


@app.get('/dm/updates')
def dm_updates():
    return jsonify(load_updates(current_user()))


# good: a fixed error schema with a correlation id; private responses not cached
@app.errorhandler(Exception)
def on_error(e):
    request_id = g.request_id
    logger.exception('unhandled error', extra={'request_id': request_id})
    return {'error': 'internal_error', 'request_id': request_id}, 500


@app.after_request
def no_store(resp):
    resp.headers.setdefault('Cache-Control', 'no-store')
    return resp
```

```ts
// bad (Express): any origin with cookies, framework banner, stack in the body
app.use(cors({ origin: true, credentials: true }));
app.use((err, req, res, next) => res.status(500).json({ error: err.message, stack: err.stack }));

// good
app.disable("x-powered-by");
app.use(helmet());
app.use(cors({ origin: ["https://app.example.com"], credentials: true }));
app.use((err, req, res, _next) => {
  logger.error({ err, requestId: req.id });
  res.status(500).json({ error: "internal_error", requestId: req.id });
});
```

Hono: `secureHeaders()` from `hono/secure-headers`; `cors({ origin: [...] })`.
FastAPI: `CORSMiddleware(allow_origins=[...])` (never `["*"]` with `allow_credentials=True`),
`app = FastAPI(debug=False)`.

## AWS (API Gateway + Lambda)

- **Custom domains**: `SecurityPolicy: TLS_1_2`. CloudFront in front: `MinimumProtocolVersion`
  `TLSv1.2_2021`.
- **`ANY` methods / `{proxy+}`**: expose every verb; list the methods you serve.
- **HTTP API CORS**: `CorsConfiguration` with `AllowOrigins: ['*']` and
  `AllowCredentials: true` is rejected by API Gateway, but a wildcard alone on an
  authenticated API is still worth a look.
- **Errors**: API Gateway turns an unhandled Lambda exception into a generic 502/500, which is
  fine; a handler that catches and returns `{"error": str(e)}` undoes that. Gateway responses
  (`DEFAULT_4XX`/`DEFAULT_5XX`) can add headers like `Cache-Control` to errors too.
- **Lambda**: no `DEBUG`/`FLASK_DEBUG` env vars in prod templates; logging level not `DEBUG`
  on handlers that log request bodies.

## OWASP prevention (condensed)

A repeatable hardening process; regular review of configuration across the whole stack
(orchestration files, API components, cloud services); automated configuration assessment in
every environment. TLS for all communication, internal included; only the HTTP verbs each API
needs; for browser-facing APIs a proper CORS policy and security headers; restrict incoming
content types; uniform request processing along the HTTP chain (no desync); enforced response
schemas, error responses included.
References: [OWASP Secure Headers Project](https://owasp.org/www-project-secure-headers/),
[WSTG: configuration testing](https://owasp.org/www-project-web-security-testing-guide/latest/4-Web_Application_Security_Testing/02-Configuration_and_Deployment_Management_Testing/README).
