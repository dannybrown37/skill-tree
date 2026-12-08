# API7:2023 Server Side Request Forgery

[owasp.org/API-Security/editions/2023/en/0xa7-server-side-request-forgery](https://owasp.org/API-Security/editions/2023/en/0xa7-server-side-request-forgery/)
· CWE-918.
· **New to the API list in 2023** (A10:2021 in the web list). 2025 home: **A01**. Shared code
and the metadata-endpoint notes: [../a01-broken-access-control.md](../a01-broken-access-control.md).

The API fetches a URL the caller chose. OWASP names the API-shaped sources: **webhooks, file
fetching from URLs, custom SSO, and URL previews**. The danger is whatever sits on the
server's network: cloud metadata, internal admin APIs, Kubernetes and Docker control planes.

## Read for

- **Any user-supplied URL or host** reaching `requests`/`httpx`/`urllib`/`fetch`/`axios`/
  `got`, an SDK client's `endpoint_url`, an image library that loads URLs, or a headless
  browser.
- **Webhook registration with a "send test" step** that shows the response to the caller
  (OWASP scenario #2: the test request reads `169.254.169.254/.../security-credentials/`).
  Blind SSRF (no response shown) still allows port scanning by timing (scenario #1).
- **Validation that a parser can fool.** `startswith('https://good.com')` passes
  `https://good.com.evil.net`; `'good.com' in url` passes `https://evil.net/?good.com`.
  Parse once with a real URL parser, compare the hostname exactly, and fetch the parsed URL.
- **Redirects followed by default.** `requests` follows them (`allow_redirects=False` to stop);
  `fetch` follows unless `redirect: "error"`/`"manual"`; axios in Node follows up
  to 21 (`maxRedirects: 0` to stop). httpx does not by default.
- **DNS rebinding.** A hostname that resolves to a public IP at check time and `127.0.0.1` at
  fetch time. Resolve, check the IP, and connect to that IP.
- **Raw responses returned.** OWASP: "Do not send raw responses to clients."

## Grep for

Checker rule: `SSRF-USER-URL` (shallow, one-file taint). By hand:

```bash
rg -n 'webhook|callback_url|callbackUrl|image_url|imageUrl|avatar_url|preview|import_url|feed_url|endpoint_url' -i --type py --type ts
rg -n 'allow_redirects|follow_redirects|redirect:\s*["\x27]|maxRedirects'
rg -n '169\.254\.169\.254|169\.254\.170\.2|metadata\.google|fd00:ec2::254'
```

## Bad / good

```python
# bad (FastAPI): webhook test fetches any URL and echoes the response
@router.post('/webhooks/test')
def test_webhook(body: WebhookIn) -> dict:
    r = requests.post(body.url, json={'ping': True}, timeout=5)
    return {'status': r.status_code, 'body': r.text}


# good: https only, allowlisted or public-only targets, no redirects, no echo
@router.post('/webhooks/test')
def test_webhook(body: WebhookIn) -> dict:
    url = urlsplit(body.url)
    if (
        url.scheme != 'https'
        or not url.hostname
        or resolves_to_private(url.hostname)
    ):
        raise HTTPException(status_code=400, detail='webhook URL not allowed')
    r = requests.post(
        body.url, json={'ping': True}, timeout=5, allow_redirects=False
    )
    return {'delivered': 200 <= r.status_code < 300}
```

```ts
// bad (Hono): profile picture from a URL (OWASP scenario #1)
app.post("/profile/picture", async (c) => {
  const { picture_url } = await c.req.json();
  const img = await fetch(picture_url);
  await savePicture(c.get("userId"), await img.arrayBuffer());
  return c.body(null, 204);
});

// good: allowlisted hosts, parsed once, redirects refused, type and size checked
const IMAGE_HOSTS = new Set(["lh3.googleusercontent.com", "gravatar.com"]);
app.post("/profile/picture", async (c) => {
  const url = new URL((await c.req.json()).picture_url);
  if (url.protocol !== "https:" || !IMAGE_HOSTS.has(url.hostname)) return c.text("bad url", 400);
  const img = await fetch(url, { redirect: "error", signal: AbortSignal.timeout(5000) });
  if (!img.headers.get("content-type")?.startsWith("image/")) return c.text("not an image", 400);
  await savePicture(c.get("userId"), await img.arrayBuffer());
  return c.body(null, 204);
});
```

## AWS (API Gateway + Lambda)

- Lambda has no instance metadata endpoint, but its credentials are in environment variables
  and `urllib` will happily read `file:///proc/self/environ`. Allowlist the scheme.
- A Lambda in a VPC can reach internal ALBs, RDS, ElastiCache and other services by private
  IP. An SSRF there is a pivot into the VPC; keep fetchers in a function with no VPC access
  or behind an egress proxy.
- On EC2/ECS, require IMDSv2 (`HttpTokens: required`); ECS task credentials live at
  `169.254.170.2`.
- API Gateway HTTP proxy integrations with a path variable in the backend URI
  (`http://internal/{proxy}`) forward caller-chosen paths to the backend: scope them.

## OWASP prevention (condensed)

Isolate the fetching mechanism on the network; allowlist remote origins, URL schemes and
ports, and media types; disable redirects; use one well-tested URL parser; validate and
sanitize all client input; never return raw responses.
Cheat sheet: [SSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).
