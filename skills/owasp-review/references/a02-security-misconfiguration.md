# A02:2025 Security Misconfiguration

[top10.owasp.org/2025/A02_2025-Security_Misconfiguration](https://top10.owasp.org/2025/A02_2025-Security_Misconfiguration/)
· 16 CWEs, incl. CWE-16 configuration, CWE-260 password in config file, CWE-489 active debug
code, CWE-526 secrets in environment variables, CWE-611/776 **XXE**, CWE-614/1004 cookie
flags, CWE-942 permissive CORS.
· Was A05:2021 and A6:2017; **XXE (A4:2017) has lived here since 2021**.

Up from #5 to #2. Defaults left on, debug in production, verbose errors, open cloud storage,
missing security headers.

## Read for

- Debug/dev settings reachable in prod: `DEBUG`, Werkzeug debugger, FastAPI `debug=True`,
  `/docs` exposed on an internal-only API, stack traces in responses (also A10).
- CORS: an allowlist that is really `*`, or an origin reflected from the request header with
  `credentials: true`.
- Cookies: session cookie without `HttpOnly`, `Secure`, `SameSite`.
- Security headers on the HTML-serving side (CSP, HSTS, `X-Content-Type-Options`), usually set
  at CloudFront/API Gateway rather than in code.
- Static keys anywhere config lives: `.env` committed, Lambda env vars with literal secrets,
  CI variables echoed. OWASP prevention prefers federation and short-lived role credentials.

## Grep for

Checker rules: `DEBUG-ENABLED`, `CORS-WILDCARD`, `COOKIE-FLAGS`, `XXE-PARSER`, and
`SECRET-LITERAL` when it fires in a template or `.env` (reported here as CWE-260). By hand:

```bash
rg -n 'lxml|xml\.etree|xml\.dom|xml\.sax|xmlrpc|fast-xml-parser|libxmljs|xml2js'
rg -n 'docs_url|openapi_url|swagger' --type py
rg -n 'helmet\(|Content-Security-Policy|Strict-Transport-Security'
```

## Bad / good

```python
# bad: wildcard CORS, debug on, cookie readable by scripts
app = FastAPI(debug=True)
app.add_middleware(CORSMiddleware, allow_origins=['*'], allow_credentials=True)
response.set_cookie('session', sid, httponly=False)

# good
app = FastAPI(debug=settings.debug)  # False unless set
app.add_middleware(
    CORSMiddleware,
    allow_origins=['https://app.example.com'],
    allow_credentials=True,
)
response.set_cookie(
    '__Host-session', sid, httponly=True, secure=True, samesite='lax'
)
```

```python
# bad: XXE -- lxml resolving entities from an uploaded document
tree = etree.fromstring(body, etree.XMLParser(resolve_entities=True))

# good: defusedxml rejects DTDs and entity tricks
from defusedxml.ElementTree import fromstring

tree = fromstring(body)
```

```ts
// bad: reflects any origin with credentials
app.use(cors({ origin: true, credentials: true }));
// good
app.use(cors({ origin: ["https://app.example.com"], credentials: true }));
```

## AWS

- Lambda environment variables holding secrets in plain text (`DB_PASSWORD: hunter2`) are
  visible to anyone with `lambda:GetFunctionConfiguration`. Reference Secrets Manager
  (`{{resolve:secretsmanager:...}}` only resolves at deploy, so prefer fetching at runtime
  with the Parameters and Secrets extension).
  [Secrets Management cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
- API Gateway CORS `AllowOrigins: ['*']` / `Cors.ALL_ORIGINS` on an authenticated API.
- S3: the 2025 page's scenario #4 is cloud storage open to the Internet by default sharing
  settings, and its prevention list says to review S3 bucket permissions. The checker files
  public buckets under A01 by CWE (CWE-552); mention both if you report it.
- No security headers: CloudFront `ResponseHeadersPolicy` missing on the distribution in front
  of the React app.

## XXE (A4:2017), still real

Python's stdlib parsers don't fetch external entities by default, but lxml with
`resolve_entities=True`/`load_dtd=True`, custom resolvers, and `xmlrpc` (decompression bombs)
do damage. Use `defusedxml` for anything untrusted. Node: avoid libxmljs `noent: true`.
[XXE Prevention cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html),
[A4:2017](https://owasp.org/www-project-top-ten/2017/A4_2017-XML_External_Entities_(XXE)).

## OWASP prevention (condensed)

Repeatable automated hardening, same config in every environment with different credentials;
minimal platform; review cloud storage permissions in patch management; segment with security
groups; send security headers; verify configuration automatically; a central handler for error
messages; identity federation and short-lived credentials instead of static keys.

Cheat sheets: [Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html),
[XXE Prevention](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html),
[Infrastructure as Code Security](https://cheatsheetseries.owasp.org/cheatsheets/Infrastructure_as_Code_Security_Cheat_Sheet.html).
