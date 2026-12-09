# API4:2023 Unrestricted Resource Consumption

[owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption](https://owasp.org/API-Security/editions/2023/en/0xa4-unrestricted-resource-consumption/)
· CWE-400 uncontrolled resource consumption, CWE-770 allocation without limits, CWE-799
improper control of interaction frequency.
· Was API4:2019 Lack of Resources & Rate Limiting. 2025 home: **A06** (missing rate limits and
quotas are design). Shared notes: [../a06-insecure-design.md](../a06-insecure-design.md).

Every request costs CPU, memory, bandwidth or money, and a missing limit lets one caller spend
it all. In serverless the usual impact is the bill, not an outage: Lambda scales, and the SMS
provider charges per message.

## Read for

OWASP's list of limits, each as a question for the diff:

- **Page size.** `limit`/`per_page`/`first` taken from the query with no maximum. A
  `?limit=1000000` that reaches `LIMIT`/`Limit=` or an unbounded DynamoDB `Scan`/paginator loop.
- **Payload size.** Max body size, string lengths, array lengths, upload size (also for
  presigned S3 uploads: `content-length-range`). Starlette/FastAPI have no default body limit;
  Flask's `MAX_CONTENT_LENGTH` defaults to none; Express `json()` defaults to 100kb.
- **Operations per request.** GraphQL batching and aliases, bulk endpoints taking arrays,
  query depth and complexity.
- **Paid side effects.** SMS, email, voice, LLM calls, third-party lookups, thumbnail
  generation triggered per request with no per-user and per-target limit (OWASP scenario #1:
  a "forgot password" SMS flood).
- **Execution limits.** Timeouts on handlers and on outbound calls; regexes run on user input
  (ReDoS); image/PDF/zip processing of user files (decompression bombs).
- **Spending limits.** Provider spend caps or, where none exist, billing alerts.

## Grep for

Checker: repo-level NOTE when API Gateway is defined with no throttling, usage plan or WAF
rate rule. `OUTBOUND-NO-TIMEOUT` covers calls that can hang. By hand:

```bash
rg -n "(limit|per_page|page_size|pageSize|first|take)\b" --type py --type ts | rg -i 'query|args|params|req\.'
rg -n 'MAX_CONTENT_LENGTH|bodyLimit|express\.json\(|maxFileSize|content-length-range'
rg -n 'ApolloServer|graphqlHTTP|createYoga|strawberry|graphene|allowBatchedHttpRequests|depthLimit|costAnalysis'
rg -n 'sns.*publish|send_sms|SendEmail|twilio|messages\.create|openai|anthropic' --type py --type ts
```

## Bad / good

```python
# bad (FastAPI): caller picks the page size; Scan reads the whole table to filter it
@router.get('/events')
def list_events(limit: int = 50, user: User = Depends(current_user)):
    return table.scan(FilterExpression=Attr('owner').eq(user.id), Limit=limit)[
        'Items'
    ]


# good: bounded page size, a key-condition query, a cursor
@router.get('/events')
def list_events(
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    cursor: str | None = None,
    user: User = Depends(current_user),
):
    kwargs = {'ExclusiveStartKey': decode_cursor(cursor)} if cursor else {}
    page = table.query(
        KeyConditionExpression=Key('pk').eq(f'USER#{user.id}'),
        Limit=limit,
        **kwargs,
    )
    return {
        'items': page['Items'],
        'cursor': encode_cursor(page.get('LastEvaluatedKey')),
    }
```

```ts
// bad (Hono): one SMS per request, no limit per phone number or caller
app.post("/forgot-password", async (c) => {
  const { phone } = await c.req.json();
  await sms.send(phone, makeCode());
  return c.body(null, 202);
});

// good: body size cap, per-target and per-source limits, same answer either way
app.post(
  "/forgot-password",
  bodyLimit({ maxSize: 1024 }),
  rateLimiter({ windowMs: 15 * 60_000, limit: 5, keyGenerator: (c) => c.req.header("x-forwarded-for") ?? "" }),
  async (c) => {
    const { phone } = ForgotPassword.parse(await c.req.json());
    if (await quota.take(`sms:${phone}`, { perHour: 3 })) await sms.send(phone, makeCode());
    return c.body(null, 202);
  },
);
```

GraphQL: disable or cap batching (`allowBatchedHttpRequests` is off by default in Apollo
Server 4; keep it off or cap the array length), add depth and cost limits, cap list arguments.
[GraphQL cheat sheet: DoS prevention](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html#dos-prevention).

## AWS (API Gateway + Lambda)

- **Throttling.** The account-level default (10,000 rps, 5,000 burst per Region) is shared by
  every API in the account and is not a per-client limit. Set stage throttling
  (`MethodSettings` `ThrottlingRateLimit`/`ThrottlingBurstLimit` on REST,
  `DefaultRouteSettings`/`RouteSettings` on HTTP APIs), lower per-route limits on costly
  routes, usage plans per API key for partners, and WAF rate-based rules for per-IP limits.
- **Lambda.** `ReservedConcurrentExecutions` caps how far one function can scale (and what it
  can cost); `Timeout` sized to the handler (default 3 s, max 900 s), never the max for a
  request/response handler;
  `MemorySize` sized, not maxed.
- **Payloads.** API Gateway caps REST payloads at 10 MB and Lambda's synchronous payload at
  6 MB, which bounds memory but not cost: validate smaller limits in the handler.
- **Paid services.** SNS SMS has an account-level monthly spend limit; set it. AWS Budgets
  alarms for everything else (OWASP scenario #3 is a bill going from $13 to $8k).

## OWASP prevention (condensed)

Run on platforms that limit memory, CPU, restarts, file descriptors and processes
(containers, serverless); cap the size of every incoming parameter and payload; rate-limit,
tuned per endpoint; limit how often a client can run one operation (OTP validation, password
recovery); validate the parameter that controls how many records come back; spending limits
or billing alerts on every integrated provider.
Cheat sheets: [Web Service Security: availability](https://cheatsheetseries.owasp.org/cheatsheets/Web_Service_Security_Cheat_Sheet.html#availability),
[GraphQL: batching attacks](https://cheatsheetseries.owasp.org/cheatsheets/GraphQL_Cheat_Sheet.html#mitigating-batching-attacks).
