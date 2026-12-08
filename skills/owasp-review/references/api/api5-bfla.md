# API5:2023 Broken Function Level Authorization

[owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization](https://owasp.org/API-Security/editions/2023/en/0xa5-broken-function-level-authorization/)
· CWE-285 improper authorization.
· 2025 home: **A01** (function-level checks). Shared code:
[../a01-broken-access-control.md](../a01-broken-access-control.md).

The caller reaches a *function* their role shouldn't: an admin endpoint, an export, a
`DELETE` where they were only meant to `GET`. Unlike [API1](api1-bola.md), the object doesn't
matter; the endpoint itself is off-limits.

## Read for

OWASP's three questions, applied to the diff:

- **Can a regular user reach administrative endpoints?** Admin routes are often *not* under
  `/admin` (OWASP: "Don't assume that an API endpoint is regular or administrative only based
  on the URL path"). Look for routes that create invites, change roles, export all users,
  impersonate, refund, or toggle features.
- **Can they change the HTTP method?** One handler bound to several methods
  (`methods=['GET', 'POST', 'DELETE']`, `app.all`, `ANY` in API Gateway) where the role check
  only runs on some. `GET /invites/{id}` is public by design; `POST /invites/new` must not be.
- **Can group X reach group Y's function by guessing the URL?** `/api/v1/users/export_all`,
  `/internal/*`, `/debug/*`.
- **Where the check lives.** Deny by default: a router- or app-level dependency, with explicit
  opt-outs for public routes. A per-route decorator that new routes can forget is the bug
  waiting to happen. Role checks only in the React app don't count.
- **Role from where?** A role read from the request body, a header, or an unsigned cookie,
  rather than a verified token claim or the database.

## Grep for

No checker rule. By hand:

```bash
rg -n 'admin|export|impersonat|invite|role|refund|feature_flag|internal' --type py --type ts | rg -n 'route|router|app\.|@'
rg -n "methods=\[|app\.all\(|router\.all\(|\.on\(\[|HttpMethod: ANY|Method: ANY|\"ANY\"" 
rg -n 'is_admin|isAdmin|role ?==|roles\.includes|cognito:groups|require_role|requireRole|hasRole'
```

## Bad / good

```python
# bad (FastAPI): mounted next to user routes, only authenticated
router = APIRouter(prefix='/users', dependencies=[Depends(current_user)])


@router.get('/export_all')
def export_all() -> list[UserOut]:
    return db.scalars(select(User)).all()


# good: admin functions on their own router with a role dependency on every route
def require_admin(user: User = Depends(current_user)) -> User:
    if 'admin' not in user.roles:
        raise HTTPException(status_code=403)
    return user


admin = APIRouter(prefix='/admin', dependencies=[Depends(require_admin)])


@admin.get('/users/export')
def export_all() -> list[UserOut]:
    return db.scalars(select(User)).all()
```

```ts
// bad (Express): authentication only, no role check on either method
app.route("/invites/:id")
  .get(requireAuth, getInvite)
  .post(requireAuth, createInvite); // any user mints an admin invite (OWASP scenario #1)

// good: deny by default; admin router requires the role for every method
const admin = express.Router();
admin.use(requireAuth, requireRole("admin"));
admin.post("/invites", createInvite);
app.use("/admin", admin);
app.get("/invites/:id", getInvite); // public by design: shows an invite, creates nothing
```

## AWS (API Gateway + Lambda)

- **`ANY` methods and `{proxy+}`.** One Lambda behind `ANY /{proxy+}` does its own routing, so
  its in-code checks are the only function-level control. Read that router.
- **Lambda authorizer cache.** A REST API authorizer caches the returned policy per token
  (default TTL 300 s). If it returns `Allow` on `arn:...:*/*/*` for any valid user, every
  route is open to every user for that TTL; per-route roles must then be checked in the
  handler. If it returns only `event.methodArn`, caching causes spurious 403s on other routes.
  Either way, know which one the code does.
- **Cognito groups.** Use the `cognito:groups` claim from the verified token
  (`requestContext.authorizer.claims` / `.jwt.claims`), not a client-sent role. HTTP API JWT
  authorizers can require scopes per route (`AuthorizationScopes`).
- **IAM-authorized admin routes**: `AWS_IAM` auth with a narrow policy is often simpler than a
  role claim for internal and ops endpoints.

## OWASP prevention (condensed)

One consistent, easy-to-analyze authorization module called from all business functions; deny
by default, explicit grants per role for every function; review endpoints against the group
hierarchy; administrative controllers inherit from a base that checks the role; admin
functions inside regular controllers check the role themselves.
References: [Forced browsing](https://owasp.org/www-community/attacks/Forced_browsing),
[Authorization cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).
