# A08:2025 Software or Data Integrity Failures

[top10.owasp.org/2025/A08_2025-Software_or_Data_Integrity_Failures](https://top10.owasp.org/2025/A08_2025-Software_or_Data_Integrity_Failures/)
· 14 CWEs, incl. CWE-494 download of code without integrity check, CWE-502 **deserialization
of untrusted data**, CWE-565/784 trusting unvalidated cookies, CWE-829/830 functionality from
an untrusted source, CWE-915 mass assignment.
· Was A08:2021 Software *and* Data Integrity Failures; **Insecure Deserialization (A8:2017)
merged in for 2021**. A03 now holds the supply-chain half; this one is the trust boundary one
level below it.

Code or data is trusted without checking where it came from or that it wasn't changed.

## Read for

- **Deserialization of anything a caller can touch**: request bodies, cookies, cache entries,
  SQS/S3 objects written by another service. `pickle`, `yaml.load` without `SafeLoader`,
  `jsonpickle`, `node-serialize`.
- **Mass assignment** (CWE-915): `Model(**request.json)`, `Object.assign(user, req.body)`,
  `update_item` built from every key in the body -- a caller sets `role` or `owner_id`.
- **Unsigned state in the client**: cookies or hidden fields holding roles/prices without an
  HMAC.
- **Scripts from third-party CDNs** without Subresource Integrity.
- **Build/deploy integrity**: `curl | bash` in Dockerfiles and CI; artifacts deployed without
  being the ones CI built; webhooks accepted without signature verification (Stripe, GitHub,
  SNS message signatures).

## Grep for

Checker rules: `UNSAFE-DESERIALIZATION`, `PIPE-TO-SHELL`, `SCRIPT-NO-SRI`, `MASS-ASSIGNMENT`
(the API view of it is [API3](api/api3-bopla.md)). By hand:

```bash
rg -n '\*\*request\.(json|form)|\*\*body|Object\.assign\([^,]+, *req\.body|\.\.\.req\.body'
rg -n 'stripe-signature|x-hub-signature|SignatureVersion|verify_signature|constructEvent' -i
```

## Bad / good

```python
# bad: pickle from a cookie is remote code execution
state = pickle.loads(base64.b64decode(request.cookies['state']))
user = User(**request.json)  # caller can set is_admin

# good: data-only format, explicit fields
state = json.loads(
    signer.unsign(request.cookies['state'])
)  # itsdangerous / HMAC
user = User(
    name=payload.name, email=payload.email
)  # pydantic model with only those fields
```

```ts
// bad
Object.assign(user, req.body);
// good: a schema that strips unknown keys
const input = UpdateUser.parse(req.body);   // zod object without passthrough
Object.assign(user, { name: input.name, email: input.email });
```

```html
<!-- bad -->
<script src="https://cdn.example.com/lib.min.js"></script>
<!-- good -->
<script src="https://cdn.example.com/lib.min.js" integrity="sha384-..." crossorigin="anonymous"></script>
```

## AWS

- SNS-to-HTTPS subscribers must verify the message signature; Lambda-subscribed SNS doesn't
  need to.
- S3/SQS payloads from another account or a public upload bucket are untrusted input, so the
  deserialization rules apply.
- Lambda code signing and deploying the artifact CI built (not a rebuild on a laptop).

## Insecure Deserialization (A8:2017), still real

[A8:2017](https://owasp.org/www-project-top-ten/2017/A8_2017-Insecure_Deserialization): the
only safe pattern is not accepting serialized objects from untrusted sources (or only formats
with primitive types). Otherwise: sign and verify before loading, deserialize in a
low-privilege sandbox, log failures. Python per the
[Deserialization cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html):
never unpickle untrusted data; `yaml.safe_load`; treat `jsonpickle.decode` as a review item.
Pickle payloads often start `gASV` in base64.

## OWASP prevention (condensed)

Digital signatures for software and data; package managers pointed only at trusted
repositories (an internal vetted mirror for higher risk); review of code and config changes;
segregated, access-controlled CI/CD; no unsigned/unencrypted serialized data from untrusted
clients without an integrity check.

Cheat sheets: [Deserialization](https://cheatsheetseries.owasp.org/cheatsheets/Deserialization_Cheat_Sheet.html),
[Software Supply Chain Security](https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html),
[Infrastructure as Code Security](https://cheatsheetseries.owasp.org/cheatsheets/Infrastructure_as_Code_Security_Cheat_Sheet.html).
