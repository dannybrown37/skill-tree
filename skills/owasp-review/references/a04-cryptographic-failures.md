# A04:2025 Cryptographic Failures

[top10.owasp.org/2025/A04_2025-Cryptographic_Failures](https://top10.owasp.org/2025/A04_2025-Cryptographic_Failures/)
· 32 CWEs, incl. CWE-321 hard-coded crypto key, CWE-327 broken algorithm, CWE-328 reversible
hash, CWE-330/338 weak randomness, CWE-347 unverified signature, CWE-916 weak password hash.
· Was A02:2021; renamed in 2021 from **A3:2017 Sensitive Data Exposure** (the symptom) to the
root cause.

Missing, weak or misused cryptography: fast password hashes, MD5/SHA-1, ECB, predictable
tokens, unverified JWTs, plaintext in transit.

## Read for

- **Password storage.** Anything that hashes a password: must be Argon2id, scrypt, bcrypt
  (work factor >= 10, 72-byte limit) or PBKDF2-HMAC-SHA256 at 600,000 iterations
  ([Password Storage cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html)).
  Better: don't store passwords, use Cognito/an IdP.
- **Token generation.** Reset links, API keys, session ids, invite codes: `secrets` /
  `crypto.randomBytes`, never `random` / `Math.random` / timestamps / sequential ids.
- **JWT verification.** Signature verified with a pinned algorithm list; `exp`, `iss`, `aud`
  checked ([JWT cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/JSON_Web_Token_Cheat_Sheet.html)).
  `jsonwebtoken.decode()` and PyJWT with `verify_signature: False` don't verify anything.
- **Encryption.** AES-GCM (authenticated), random nonce, keys from KMS; no ECB, no custom
  schemes, no key = password without a KDF.
- **Transport.** HTTP URLs to internal services carrying data; TLS verification disabled
  (reported as A07, CWE-295).

## Grep for

Checker rules: `WEAK-HASH`, `WEAK-CIPHER`, `WEAK-RANDOM`, `JWT-NO-VERIFY`,
`HTTP-PLAINTEXT-URL` (outbound `http://` API endpoints, CWE-319). By hand:

```bash
rg -n 'bcrypt|argon2|scrypt|pbkdf2|hashpw|sha256\(.*pass' -i
rg -n 'jwt\.(decode|verify)|jose|PyJWT|jwtVerify'
rg -nP 'http://(?!localhost|127\.0\.0\.1)' --type py --type ts
```

## Bad / good

```python
# bad: fast unsalted hash, predictable reset token
stored = hashlib.sha256(password.encode()).hexdigest()
token = ''.join(random.choice(string.ascii_letters) for _ in range(20))

# good
from argon2 import PasswordHasher

stored = PasswordHasher().hash(password)
token = secrets.token_urlsafe(32)
```

```ts
// bad: decode reads claims without checking the signature
const claims = jwt.decode(token) as Claims;

// good: verify signature, algorithm, audience and issuer
const claims = jwt.verify(token, publicKey, {
  algorithms: ["RS256"], audience: "api://orders", issuer: ISSUER,
}) as Claims;
```

## AWS

- DynamoDB, S3, SQS, SNS, RDS: encryption at rest is on by default for most, but templates can
  still turn it off (`StorageEncrypted: false`, `SSEEnabled: false`); the checker reports that as
  `ENCRYPTION-DISABLED` under A06 by CWE-311 mapping. Customer-managed KMS keys for regulated
  data.
- S3 bucket policy denying `aws:SecureTransport: false`; API Gateway custom domains on a TLS 1.2
  security policy.
- API Gateway JWT authorizers do verify signature, `iss` and `aud` -- but only if configured
  with the right issuer/audience. A Lambda authorizer that `decode`s is a finding.

## OWASP prevention (condensed)

Classify data; keep the most sensitive keys in an HSM/KMS; encrypt sensitive data at rest; TLS
1.2+ with forward secrecy and HSTS; don't cache sensitive responses; adaptive salted password
hashing; CSPRNG for keys, IVs and tokens; authenticated encryption; avoid MD5, SHA-1, CBC and
PKCS#1 v1.5; plan for post-quantum by 2030.

Cheat sheets: [Cryptographic Storage](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html),
[Password Storage](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html),
[HSTS](https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Strict_Transport_Security_Cheat_Sheet.html),
[User Privacy Protection](https://cheatsheetseries.owasp.org/cheatsheets/User_Privacy_Protection_Cheat_Sheet.html).
