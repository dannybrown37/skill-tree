# API2:2023 Broken Authentication

[owasp.org/API-Security/editions/2023/en/0xa2-broken-authentication](https://owasp.org/API-Security/editions/2023/en/0xa2-broken-authentication/)
· CWE-204 observable response discrepancy, CWE-307 no limit on authentication attempts.
· 2025 home: **A07** (JWT signature and password hashing: **A04**). Shared code:
[../a07-authentication-failures.md](../a07-authentication-failures.md),
[../a04-cryptographic-failures.md](../a04-cryptographic-failures.md).

The API can't reliably tell who is calling: brute-forceable login, tokens it doesn't verify,
routes with no authentication at all. Password reset is an authentication endpoint.

## Read for

The OWASP list, as code questions:

- **Brute force and stuffing.** Login, OTP, password-reset and token-refresh routes: a limit
  stricter than the general API limit, per account *and* per source, plus lockout or captcha.
  **GraphQL batching** (`[{query: login...}, {query: login...}]`) or aliases can run a hundred
  attempts in one rate-limited request.
- **Tokens and passwords in the URL** (`?token=`, `?api_key=`, `?password=`). They land in
  API Gateway access logs, CloudFront logs and browser history.
- **Sensitive changes without re-auth.** Changing email, password, phone or 2FA with only the
  bearer token: steal a token, change the email, reset the password (OWASP scenario #2).
- **Token validation.** Signature verified with a pinned algorithm (`alg: none` rejected),
  `exp`, `iss` and `aud` checked. `jwt.decode` without verification in Node is the classic.
- **Weak secrets.** HS256 keys that are short, literal or have a dev fallback; passwords stored
  with MD5/SHA-1 or unsalted.
- **Service-to-service.** A microservice reachable from other services with no auth, or with a
  static shared key. "Internal" is not authentication.
- **API keys used as user auth.** OWASP: API keys identify *clients*, not users.

## Grep for

Checker rules: `APIGW-NO-AUTH`, `JWT-NO-VERIFY`, `SECRET-LITERAL`, `WEAK-HASH`, `WEAK-RANDOM`.
By hand:

```bash
rg -n '(token|api_?key|password|secret)=' --glob '*.{py,ts,js}' | rg -i 'url|query|params|\?'
rg -n 'login|signin|reset|forgot|otp|verify_code|refresh' --type py --type ts -l   # then look for a limiter
rg -n 'limiter\.limit|rateLimit\(|slowapi|flask_limiter|express-rate-limit|hono-rate-limiter'
rg -n 'x-api-key|ApiKeyRequired|apiKeyRequired'
```

## Bad / good

```python
# bad (Flask): unlimited guesses, and a different message tells the caller the user exists
@app.post('/login')
def login():
    user = User.query.filter_by(email=request.json['email']).first()
    if user is None:
        return {'error': 'no such user'}, 404
    if not check_password_hash(user.pw_hash, request.json['password']):
        return {'error': 'wrong password'}, 401
    return {'token': issue_token(user)}


# good: flask-limiter on the route, one answer for both failures
@app.post('/login')
@limiter.limit('5 per minute; 20 per hour')
def login():
    user = User.query.filter_by(email=request.json['email']).first()
    if user is None or not check_password_hash(
        user.pw_hash, request.json['password']
    ):
        return {'error': 'invalid credentials'}, 401
    return {'token': issue_token(user)}
```

```ts
// bad (Express): email change on the bearer token alone
app.put("/account/email", requireAuth, async (req, res) => {
  await users.update(req.userId, { email: req.body.email });
  res.sendStatus(204);
});

// good: re-authenticate, and confirm via the new address before switching
app.put("/account/email", requireAuth, async (req, res) => {
  const user = await users.get(req.userId);
  if (!(await argon2.verify(user.pwHash, req.body.currentPassword))) return res.sendStatus(401);
  await sendEmailChangeConfirmation(user, req.body.email);
  res.sendStatus(202);
});
```

## AWS (API Gateway + Lambda)

- Every route has an authorizer: Cognito user pool or JWT authorizer (HTTP API checks `iss`
  and `aud` for you), IAM for service-to-service, or a Lambda authorizer that verifies the
  signature itself. `AuthorizationType: NONE` / `Auth: Authorizer: NONE` needs a reason.
- `ApiKeyRequired: true` and usage plans are throttling and metering, not authentication.
- Cognito: enable advanced security / threat protection (compromised-credential checks,
  adaptive auth) and MFA for sensitive pools.
- Route-level throttling on `/login`, `/forgot-password`, `/otp/verify` lower than the stage
  default; a WAF rate-based rule scoped to those paths.

## OWASP prevention (condensed)

Know every authentication flow (mobile, web, deep links); use standards for auth, tokens and
password storage instead of inventing them; treat credential recovery like login for brute
force and lockout; re-authenticate for sensitive changes; MFA where possible; anti-brute-force
stricter than normal rate limits; weak-password checks; API keys for clients, not users.
Cheat sheets: [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html),
[Key Management](https://cheatsheetseries.owasp.org/cheatsheets/Key_Management_Cheat_Sheet.html),
[JSON Web Token](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_Cheat_Sheet.html).
