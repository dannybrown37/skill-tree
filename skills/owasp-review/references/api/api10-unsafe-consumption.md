# API10:2023 Unsafe Consumption of APIs

[owasp.org/API-Security/editions/2023/en/0xaa-unsafe-consumption-of-apis](https://owasp.org/API-Security/editions/2023/en/0xaa-unsafe-consumption-of-apis/)
· CWE-20 improper input validation, CWE-200 exposure of sensitive information, CWE-319
cleartext transmission.
· **New in 2023.** 2025 home depends on the symptom: **A05** (partner data reaches a query),
**A04** (no TLS), **A10** (no timeout, unhandled failure), **A01** (followed redirect leaks
data).

Data from a third-party API is input. Developers trust a well-known provider's response more
than a user's request, so attackers go after the provider, or plant a payload where the
provider will hand it to you (OWASP scenario #3: a git repo named `'; drop db;--`).

## Read for

OWASP's five conditions, each checkable in a diff:

- **Unencrypted channel.** An `http://` partner URL, or TLS verification turned off.
- **No validation of what comes back.** Partner JSON used without a schema; its fields going
  into SQL, shell, HTML, file paths, or another API call. Webhook payloads trusted without a
  signature check (Stripe, GitHub, SNS all sign theirs).
- **Blindly following redirects.** A compromised partner answers `308` to your POST, and the
  client repeats it, body and auth header included, to the attacker (OWASP scenario #2).
  `requests` re-sends the body on 307/308 and drops `Authorization` only on a host change.
- **No limit on what you process.** Unbounded response bodies read into memory, unbounded
  pagination loops over a partner API.
- **No timeouts.** `requests` and `urllib` wait forever by default; `fetch` and axios have no
  short default either. A slow partner then holds your Lambda until its own timeout.

## Grep for

Checker rules: `OUTBOUND-NO-TIMEOUT` (Python `requests`/`urlopen`), `HTTP-PLAINTEXT-URL`,
`TLS-NO-VERIFY`. By hand:

```bash
rg -n '\.json\(\)' --type py --type ts | rg -v 'request\.|req\.' # partner responses: validated after?
rg -n 'allow_redirects|follow_redirects|redirect:|maxRedirects'
rg -n 'stripe-signature|x-hub-signature|constructEvent|verify_signature|SignatureVersion' -i
rg -n 'fetch\(|axios\.|got\(' --type ts | rg -v 'signal|timeout'
```

## Bad / good

```python
# bad (Lambda): partner address goes straight into SQL; no timeout; redirects followed
def enrich(event, context):
    biz = requests.get(f'{ENRICH_URL}/business/{event["id"]}').json()
    cur.execute(f"INSERT INTO places (name) VALUES ('{biz['name']}')")


# good: timeout, no redirects, schema-validated, bound parameters
class Business(BaseModel):
    name: str = Field(max_length=200)


def enrich(event, context):
    resp = requests.get(
        f'{ENRICH_URL}/business/{quote(event["id"], safe="")}',
        timeout=(3, 10),
        allow_redirects=False,
    )
    resp.raise_for_status()
    biz = Business.model_validate(resp.json())
    cur.execute('INSERT INTO places (name) VALUES (%s)', (biz.name,))
```

```ts
// bad (Express): webhook trusted as-is
app.post("/webhooks/stripe", express.json(), async (req, res) => {
  if (req.body.type === "checkout.session.completed") await markPaid(req.body.data.object.id);
  res.sendStatus(200);
});

// good: verify the signature on the raw body, then act
app.post("/webhooks/stripe", express.raw({ type: "application/json" }), async (req, res) => {
  let event: Stripe.Event;
  try {
    event = stripe.webhooks.constructEvent(req.body, req.header("stripe-signature") ?? "", WEBHOOK_SECRET);
  } catch {
    return res.sendStatus(400);
  }
  if (event.type === "checkout.session.completed") await markPaid(event.data.object.id);
  res.sendStatus(200);
});

// outbound: a timeout and no redirects
const r = await fetch(`${PARTNER}/v1/score`, { signal: AbortSignal.timeout(5000), redirect: "error" });
const score = Score.parse(await r.json());
```

## AWS (API Gateway + Lambda)

- Outbound timeouts shorter than the Lambda `Timeout`, which is shorter than API Gateway's
  integration timeout (29 s default), so a slow partner surfaces as a handled error rather
  than a gateway 504 with work still running.
- SNS → Lambda/HTTPS: verify the message signature (`SignatureVersion: 2`) for HTTPS
  subscriptions; EventBridge partner sources and SQS messages from another account are
  partner input too.
- Secrets for partner APIs in Secrets Manager, scoped per function.
- Egress: a NAT gateway or VPC endpoint policy that limits where functions can call.

## OWASP prevention (condensed)

Assess a provider's API security posture before integrating; TLS for every interaction;
validate and sanitize data from integrated APIs before use; allowlist the locations an
integration may redirect you to, never follow redirects blindly.
Cheat sheets: [Web Service Security](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html),
[Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html),
[Injection Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Injection_Prevention_Cheat_Sheet.html).
