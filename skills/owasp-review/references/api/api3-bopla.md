# API3:2023 Broken Object Property Level Authorization

[owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization](https://owasp.org/API-Security/editions/2023/en/0xa3-broken-object-property-level-authorization/)
· CWE-213 exposure through incompatible policies, CWE-915 mass assignment.
· Merges 2019's API3 Excessive Data Exposure and API6 Mass Assignment.
· 2025 home: **A08** for mass assignment (CWE-915), **A01** for reading fields you shouldn't.
Shared code: [../a08-integrity-failures.md](../a08-integrity-failures.md).

The caller may see the object, but not every field of it, and may edit some fields but not
`role`, `price`, `blocked` or `owner_id`. Two directions, one root cause: no per-property
authorization.

## Read for

**Read side (excessive data exposure)**

- Handlers that return the whole model: `return user`, `jsonify(user.to_dict())`,
  `res.json(row)`, `SELECT *` straight to the response. The UI hiding a field is not access
  control; the JSON still has it.
- FastAPI routes with no `response_model` (or a return type that is the ORM model). Pydantic
  output models that include `password_hash`, `email`, `stripe_customer_id`, internal flags.
- GraphQL types exposing fields with no field-level resolver check (`recentLocation` on a
  reported user, OWASP scenario #1).
- Error and "related object" payloads: `reportedUser { fullName }` leaks through a nested type.

**Write side (mass assignment)**

- Request bodies bound wholesale: `Model(**body)`, `Object.assign(row, req.body)`,
  `{...req.body}`, `data: req.body`, `update_item` with an `UpdateExpression` built from every
  key in the body.
- Input schemas that allow extra keys: Pydantic default is to *ignore* extras (fine), but
  `extra='allow'` or `model_dump()` of a model that has `role` in it is not; Zod `.passthrough()`.
- One schema shared by "user edits own profile" and "admin edits user".

## Grep for

Checker rule: `MASS-ASSIGNMENT`. By hand:

```bash
rg -n 'response_model|-> \w+Out\b' --type py                          # routes without one stand out
rg -n 'to_dict\(\)|__dict__|model_dump\(\)|\.toJSON\(\)|res\.json\((row|user|item|result)\)'
rg -n "extra\s*=\s*['\"]allow|\.passthrough\(\)|additionalProperties:\s*true"
rg -n 'UpdateExpression' --type py --type ts                            # built from body keys?
```

## Bad / good

```python
# bad (FastAPI): returns the ORM row (password_hash included) and accepts any column
@router.patch('/me')
def update_me(body: dict, user: User = Depends(current_user)):
    for key, value in body.items():
        setattr(user, key, value)  # caller sends {"role": "admin"}
    db.commit()
    return user


# good: an input schema of writable fields, an output schema of readable ones
class ProfileIn(BaseModel):
    model_config = ConfigDict(extra='forbid')
    display_name: str | None = None
    bio: str | None = Field(default=None, max_length=500)


class ProfileOut(BaseModel):
    id: int
    display_name: str
    bio: str | None


@router.patch('/me', response_model=ProfileOut)
def update_me(body: ProfileIn, user: User = Depends(current_user)) -> User:
    for key, value in body.model_dump(exclude_unset=True).items():
        setattr(user, key, value)
    db.commit()
    return user
```

```ts
// bad (Express): booking price comes from the host's request (OWASP scenario #2)
app.post("/host/approve_booking", requireAuth, async (req, res) => {
  const booking = await bookings.get(req.body.id);
  Object.assign(booking, req.body); // total_stay_price included
  await bookings.save(booking);
  res.json(booking);
});

// good: Zod strips unknown keys by default; .strict() rejects them outright
const Approve = z.object({ id: z.string(), approved: z.boolean(), comment: z.string().max(500) }).strict();
app.post("/host/approve_booking", requireAuth, async (req, res) => {
  const input = Approve.parse(req.body);
  const booking = await bookings.getForHost(input.id, req.userId);
  if (!booking) return res.sendStatus(404);
  await bookings.save({ ...booking, approved: input.approved, comment: input.comment });
  res.json(pick(booking, ["id", "approved", "comment"]));
});
```

## AWS (API Gateway + Lambda)

- REST API request validation: a `Model` (JSON Schema) with `"additionalProperties": false`
  and a `RequestValidator` with `ValidateRequestBody: true` rejects unknown keys before the
  Lambda runs. HTTP APIs have no request validation; do it in the handler.
- DynamoDB: build `UpdateExpression` from an allowlist of attribute names, never from
  `body.keys()`. `put_item(Item={**body, ...})` lets the caller set `pk`, `owner`, `role`.
- AppSync: field-level authorization directives / resolvers on sensitive fields.

## OWASP prevention (condensed)

Check the caller may see each property you return; avoid generic `to_json()`/`to_string()` and
pick fields explicitly; avoid automatic binding of client input to object properties; allow
changes only to properties the client should update; schema-based response validation; keep
responses to the minimum the endpoint needs.
Cheat sheet: [Mass Assignment](https://cheatsheetseries.owasp.org/cheatsheets/Mass_Assignment_Cheat_Sheet.html).
