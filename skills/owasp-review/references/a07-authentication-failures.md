# A07:2025 Authentication Failures

[top10.owasp.org/2025/A07_2025-Authentication_Failures](https://top10.owasp.org/2025/A07_2025-Authentication_Failures/)
· 36 CWEs, incl. CWE-287 improper authentication, CWE-295 improper certificate validation,
CWE-306 missing authentication for a critical function, CWE-307 no brute-force limit,
CWE-384 session fixation, CWE-613 insufficient session expiration, CWE-798 hard-coded
credentials.
· Was A07:2021 Identification and Authentication Failures and A2:2017 Broken Authentication.

The system accepts an identity it shouldn't: no auth on a route, guessable or stuffed
credentials, sessions that never die, tokens accepted for the wrong audience.

## Read for

- **Unauthenticated routes.** Every API Gateway method / HTTP API route / function URL:
  which authorizer? A route that should be public says so in the template or a comment.
  Middleware order in Express/Hono: auth registered *after* the routes it should protect.
- **Hard-coded credentials**: keys in code, a literal fallback when the env var is missing
  (`process.env.JWT_SECRET || "dev-secret"` ships to prod the day the variable is unset).
- **Token validation**: `aud`, `iss`, `exp` checked; tokens for one service rejected by another.
- **Brute force**: login/OTP endpoints without throttling or lockout; different error messages
  for "no such user" and "wrong password" (account enumeration).
- **Sessions**: new id after login; server-side invalidation on logout; idle and absolute
  timeouts; no tokens in URLs or `localStorage`.
- **TLS verification disabled** on outbound calls (`verify=False`, `rejectUnauthorized: false`)
  lets anyone on the path impersonate the server (CWE-295).

## Grep for

Checker rules: `APIGW-NO-AUTH`, `SECRET-LITERAL` (in code), `TLS-NO-VERIFY`. By hand:

```bash
rg -n 'Authorizer|authorizer|AuthorizationType|authType|Auth:' --glob '*.{yaml,yml,json,ts,tf}'
rg -n 'app\.(use|get|post|put|delete)\(' --type ts   # check auth middleware order
rg -n 'localStorage\.(set|get)Item\(.*(token|jwt)' -i
```

## Bad / good

```yaml
# bad: SAM/CloudFormation route with no authorizer
GetOrder:
  Type: AWS::ApiGateway::Method
  Properties:
    AuthorizationType: NONE
    HttpMethod: GET

# good
GetOrder:
  Type: AWS::ApiGateway::Method
  Properties:
    AuthorizationType: COGNITO_USER_POOLS
    AuthorizerId: !Ref CognitoAuthorizer
    HttpMethod: GET
```

```python
# bad
JWT_SECRET = os.environ.get('JWT_SECRET', 'dev-secret-123')
requests.post(PAYMENTS_URL, json=payload, verify=False)

# good: fail at startup if the secret is missing; keep TLS verification on
JWT_SECRET = os.environ['JWT_SECRET']
requests.post(PAYMENTS_URL, json=payload, timeout=10)
```

```ts
// bad: auth registered after the routes it should protect
app.get("/orders/:id", getOrder);
app.use(requireAuth);
// good
app.use(requireAuth);
app.get("/orders/:id", getOrder);
```

## AWS

- `AuthorizationType: NONE`, `authorization = "NONE"`, `FunctionUrlAuthType.NONE`,
  `HttpNoneAuthorizer`. Exceptions to confirm, not assume: CORS `OPTIONS` preflights, health
  checks, webhooks that verify an HMAC signature in code.
- Serverless Framework `http`/`httpApi` events with no `authorizer:` key: the checker can't see
  an absence, so read `serverless.yml` by hand.
- Cognito: MFA setting, password policy, advanced security (compromised-credential checks),
  `PreventUserExistenceErrors: ENABLED` on the app client.
- Secrets Manager for credentials, with rotation; IAM roles instead of access keys anywhere
  code runs in AWS.

## OWASP prevention (condensed)

MFA; allow password managers; no default credentials; check new passwords against the worst
10,000 and breached lists; NIST 800-63B length rules, no forced rotation; identical messages
for every outcome; throttle failed logins without enabling DoS, and alert; server-side session
manager issuing a new high-entropy id after login, expired on logout/idle/absolute timeout;
prefer a proven identity system; validate `aud`, `iss` and scopes.

Cheat sheets: [Authentication](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html),
[Session Management](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html),
[Secrets Management](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html),
[Transport Layer Security](https://cheatsheetseries.owasp.org/cheatsheets/Transport_Layer_Security_Cheat_Sheet.html).
