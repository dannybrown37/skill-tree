# A01:2025 Broken Access Control

[top10.owasp.org/2025/A01_2025-Broken_Access_Control](https://top10.owasp.org/2025/A01_2025-Broken_Access_Control/)
· 40 CWEs, incl. CWE-22 path traversal, CWE-639 user-controlled key (IDOR), CWE-862/863
missing/incorrect authorization, CWE-601 open redirect, CWE-352 CSRF, CWE-918 SSRF.
· Was A01:2021 and A5:2017; **SSRF (A10:2021) merged in for 2025**.

A user acts outside their permissions: reads another tenant's record, calls an admin route,
or makes the server fetch something on their behalf. OWASP found some form of it in every
application tested.

## Read for (the checker can't decide these)

- **IDOR / missing ownership check.** Every handler that takes an id (path, query, body)
  and loads a record: is the lookup scoped to the caller? `get_item(Key={"pk": order_id})`
  with no `owner == caller` comparison is the finding. This is the most common high in
  serverless code and no regex sees it.
- **Caller identity from the request.** `user_id` read from the body/query instead of the
  verified token (`requestContext.authorizer.claims.sub`, `request.state.user`).
- **Function-level checks.** Admin routes that rely on the UI hiding the button; checks done
  only in React. OWASP scenario #3: `curl https://example.com/app/admin_getappInfo`.
- **Deny by default.** A router/middleware that is opt-in per route, where a new route
  without the decorator is public.
- **CORS + credentials**, JWT kept valid after logout, CSRF on cookie-auth forms.

## Grep for

Checker rules: `SSRF-USER-URL`, `PATH-USER-INPUT`, `REDIRECT-USER-INPUT`,
`IAM-WILDCARD-ACTION`, `IAM-SERVICE-WILDCARD`, `IAM-ADMIN-POLICY`, `IAM-PUBLIC-PRINCIPAL`,
`S3-PUBLIC`, `IMDSV1-ALLOWED`. By hand:

```bash
rg -n 'get_item|GetItemCommand|query\(|findUnique|findById|\.get\(' --type py --type ts
rg -n 'pathParameters|req\.params|request\.path_params|event\["pathParameters"\]'
rg -n '169\.254\.169\.254|metadata\.google|fd00:ec2::254'
```

## Bad / good

```python
# bad: any authenticated user reads any order (IDOR)
def get_order(event, context):
    order_id = event['pathParameters']['id']
    return table.get_item(Key={'pk': f'ORDER#{order_id}'})['Item']


# good: the key includes the verified caller, so another user's id is a miss
def get_order(event, context):
    caller = event['requestContext']['authorizer']['jwt']['claims']['sub']
    order_id = event['pathParameters']['id']
    item = table.get_item(
        Key={'pk': f'USER#{caller}', 'sk': f'ORDER#{order_id}'}
    ).get('Item')
    if item is None:
        return {'statusCode': 404}  # same answer for "missing" and "not yours"
    return item
```

```ts
// bad: SSRF -- the caller picks the URL, including http://169.254.169.254/
app.get("/preview", async (req, res) => {
  const r = await fetch(req.query.url as string);
  res.send(await r.text());
});

// good: the caller picks an allowlisted host; redirects are not followed
const ALLOWED = new Set(["images.example.com"]);
app.get("/preview", async (req, res) => {
  const url = new URL(String(req.query.url));
  if (url.protocol !== "https:" || !ALLOWED.has(url.hostname)) return res.sendStatus(400);
  const r = await fetch(url, { redirect: "error" });
  res.send(await r.text());
});
```

## AWS

- **IAM least privilege.** `Action: "*"`, `"s3:*"`, `Resource: "*"` on data APIs,
  `AdministratorAccess` on a Lambda role. One role per function; name the table/bucket ARN.
  [Serverless/FaaS cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Serverless_FaaS_Security_Cheat_Sheet.html).
- **Resource policies.** `Principal: "*"` on a bucket, queue, topic, KMS key or Lambda
  permission without an `aws:SourceArn` / `aws:PrincipalOrgID` condition.
- **Public S3.** Block Public Access off, `PublicRead` ACL, `publicReadAccess: true`. The
  [Authorization cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html)
  calls out static resources and S3 explicitly.
- **SSRF to metadata.** On EC2/ECS, a fetch of a user URL can reach `169.254.169.254`
  (or `169.254.170.2` for ECS task credentials). Require IMDSv2 (`HttpTokens: required`).
  Lambda has no IMDS, but the function's own credentials sit in its environment, so an SSRF
  that reads `file://` or a local proxy still matters.
- **DynamoDB fine-grained access:** `dynamodb:LeadingKeys` conditions when callers hit the
  table with their own (Cognito identity pool) credentials.

## OWASP prevention (condensed)

Deny by default; implement access control once and reuse it; model it on record ownership;
disable directory listing and keep `.git`/backups out of web roots; log and alert on access
control failures; rate-limit APIs; invalidate sessions on logout and keep JWTs short-lived;
include access-control tests.
SSRF ([cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html)):
allowlist hosts, never accept a full URL, disable redirects, check every resolved IP (DNS
rebinding), block `169.254.0.0/16`, `fd00:ec2::254` and private ranges as a last resort.

Cheat sheets: [Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html),
[IDOR Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html),
[SSRF Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Server_Side_Request_Forgery_Prevention_Cheat_Sheet.html).
