# A06:2025 Insecure Design

[top10.owasp.org/2025/A06_2025-Insecure_Design](https://top10.owasp.org/2025/A06_2025-Insecure_Design/)
· 39 CWEs, incl. CWE-311/312 missing encryption / cleartext storage, CWE-362 race condition,
CWE-434 unrestricted upload, CWE-501 trust boundary violation, CWE-602 client-side
enforcement, CWE-799 interaction frequency, CWE-841 workflow enforcement.
· New in 2021 (A04:2021); slid to #6 in 2025. No 2017 predecessor.

A missing or ineffective control by design, not an implementation bug: perfect code can still
implement an unsafe flow. OWASP's examples: knowledge-based password recovery, a group-booking
discount that lets one caller reserve 600 seats, no anti-bot control on a limited drop.

This category is mostly judgement. Name it when the fix is a design change, not a one-line
patch. If the design is still on paper, or the flow itself needs rethinking, hand over to
`skill-tree:threat-model`.

## Read for

- **Business limits enforced only in the client.** Quantity, price, discount, role, plan
  tier taken from the request body (CWE-602, CWE-472).
- **Missing rate limits / quotas** on expensive or abusable actions: login, OTP, sign-up,
  password reset, report generation, LLM calls (CWE-799). API Gateway usage plans and
  throttling, WAF rate-based rules.
- **Multi-step flows with skippable steps**: checkout that accepts `status=paid` from the
  client, email verification checked only in the UI (CWE-841).
- **Race conditions** on balance/inventory/quotas: read-then-write without a conditional write
  (DynamoDB `ConditionExpression`, SQL `SELECT ... FOR UPDATE`) (CWE-362).
- **Uploads**: type trusted from the extension or `Content-Type`; served back from the same
  origin; no size limit (CWE-434). Presigned S3 PUTs without `content-length-range`.
- **Tenant isolation**: a shared table or bucket where the tenant id comes from the request.
- **Secrets and PII stored in cleartext** where the design never called for encryption.

## Grep for

Checker rule: `ENCRYPTION-DISABLED`, plus a repo-level NOTE when an API Gateway API has no
throttling, usage plan or WAF rate rule ([API4](api/api4-resource-consumption.md)). By hand:

```bash
rg -n 'price|amount|discount|quantity|role|is_admin|plan' --type py --type ts | rg -i 'body|json|req\.'
rg -n 'generate_presigned_(url|post)|createPresignedPost|getSignedUrl'
rg -n 'ConditionExpression|TransactWriteItems|FOR UPDATE'
```

## Bad / good

```python
# bad: client decides the price; concurrent requests overdraw the balance
total = body['price'] * body['quantity']
balance = table.get_item(Key=key)['Item']['balance']
table.update_item(
    Key=key,
    UpdateExpression='SET balance = :b',
    ExpressionAttributeValues={':b': balance - total},
)

# good: price from the catalogue; the write fails if the balance moved or would go negative
total = catalogue.price(body['sku']) * body['quantity']
table.update_item(
    Key=key,
    UpdateExpression='SET balance = balance - :t',
    ConditionExpression='balance >= :t',
    ExpressionAttributeValues={':t': total},
)
```

```ts
// bad: presigned upload with no size or type constraint
const url = await getSignedUrl(s3, new PutObjectCommand({ Bucket, Key: req.body.name }));

// good: server-chosen key, constrained POST policy
const { url, fields } = await createPresignedPost(s3, {
  Bucket, Key: `uploads/${userId}/${randomUUID()}`,
  Conditions: [["content-length-range", 0, 5_000_000], ["eq", "$Content-Type", "image/png"]],
  Expires: 300,
});
```

## AWS

- API Gateway throttling/usage plans and WAF rate-based rules on auth endpoints.
- Per-tenant isolation: partition key prefixed with the verified tenant, IAM
  `dynamodb:LeadingKeys` where callers use their own credentials.
- Reserved concurrency on functions that call paid APIs, so abuse is bounded (also a cost
  control).

## OWASP prevention (condensed)

A secure development lifecycle with AppSec input; a library of secure design patterns / paved
road; threat-model authentication, access control, business logic and key flows; security in
user stories; plausibility checks at each tier; tests for misuse cases; separate tiers and
tenants by design.

Cheat sheet: [Secure Product Design](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Product_Design_Cheat_Sheet.html).
