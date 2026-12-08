# API1:2023 Broken Object Level Authorization

[owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
· CWE-285 improper authorization, CWE-639 authorization bypass through user-controlled key.
· 2025 home: **A01** (IDOR). Shared bad/good code: [../a01-broken-access-control.md](../a01-broken-access-control.md).

The caller is allowed to call the endpoint, but not on *that* object. They change an id in the
path, query, header or body and get someone else's record. OWASP: exploitability easy,
prevalence widespread.

## Read for

- **Every handler that takes an object id and touches a data source.** Path (`/orders/{id}`),
  query (`?account=`), body (`{"vin": ...}`), GraphQL variables, and arrays of ids in batch
  endpoints (`deleteReports(reportKeys: [...])` -- check each id, not the first).
- **What the check compares.** OWASP: comparing the token's user id with an id parameter
  "isn't a sufficient solution" -- it covers `/users/{me}` but not `/orders/{id}`, where the
  order's *owner* has to be loaded and compared, or the query scoped to the caller.
- **Writes and deletes**, not just reads. `PUT`/`PATCH`/`DELETE` on a looked-up id is the same
  bug with a worse impact.
- **List endpoints** that filter by a client-sent `owner_id` / `tenant_id` instead of the token.
- **Guessable ids** (sequential ints, shop names) make it easier, but a UUID is not the fix.
  OWASP recommends random ids *in addition to* the check.
- **Tests**: is there one that calls the endpoint as user B with user A's id?

BOLA vs BFLA: if the caller may use the endpoint but not that object, it's API1. If they
shouldn't reach the endpoint at all, it's [API5](api5-bfla.md).

## Grep for

No checker rule; this is reading. Find the id-taking handlers:

```bash
rg -n '@(app|router)\.(get|put|patch|delete)\(.*\{\w+\}' --type py      # FastAPI path params
rg -n "\.(get|put|patch|delete)\(['\"][^'\"]*:\w+" --type ts            # Express/Hono :id
rg -n "pathParameters|req\.params|c\.req\.param\(" --type py --type ts
rg -n 'get_item|GetItemCommand|findUnique|findById|\.get\(|session\.get\(' --type py --type ts
```

## Bad / good

```python
# bad (FastAPI): authenticated, but any user reads any invoice
@router.get('/invoices/{invoice_id}')
def get_invoice(
    invoice_id: int, user: User = Depends(current_user)
) -> InvoiceOut:
    return db.get(Invoice, invoice_id)


# good: the query is scoped to the caller; "not yours" and "missing" both 404
@router.get('/invoices/{invoice_id}')
def get_invoice(
    invoice_id: int, user: User = Depends(current_user)
) -> InvoiceOut:
    invoice = db.scalar(
        select(Invoice).where(
            Invoice.id == invoice_id, Invoice.owner_id == user.id
        )
    )
    if invoice is None:
        raise HTTPException(status_code=404)
    return invoice
```

```ts
// bad (Hono): deletes whichever document id the caller names
app.delete("/docs/:id", async (c) => {
  await db.doc.delete({ where: { id: c.req.param("id") } });
  return c.body(null, 204);
});

// good: the owner is part of the where clause
app.delete("/docs/:id", async (c) => {
  const { count } = await db.doc.deleteMany({
    where: { id: c.req.param("id"), ownerId: c.get("jwtPayload").sub },
  });
  return count ? c.body(null, 204) : c.notFound();
});
```

## AWS (API Gateway + Lambda)

- The caller's identity is `event.requestContext.authorizer.claims.sub` (REST, Cognito),
  `...authorizer.jwt.claims.sub` (HTTP API JWT) or what your Lambda authorizer put in
  `context`. Never a body or query field.
- DynamoDB: put the caller in the partition key (`USER#<sub>`) so another user's id is a miss,
  or check `item['owner'] == sub` after `get_item`. A `Scan` with a `FilterExpression` on a
  client-sent owner is BOLA plus a cost problem.
- Callers using their own credentials (Cognito identity pool): `dynamodb:LeadingKeys`
  condition on `${cognito-identity.amazonaws.com:sub}`.
- S3 presigned URLs: build the key from the caller's id, not a client-sent path.

## OWASP prevention (condensed)

An authorization mechanism based on user policies and hierarchy; use it in every function that
uses client input to reach a record; prefer random, unpredictable ids; write tests for the
authorization checks and don't deploy when they fail.
Cheat sheets: [Authorization](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html),
[Authorization Testing Automation](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Testing_Automation_Cheat_Sheet.html).
