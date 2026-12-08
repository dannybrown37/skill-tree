# API9:2023 Improper Inventory Management

[owasp.org/API-Security/editions/2023/en/0xa9-improper-inventory-management](https://owasp.org/API-Security/editions/2023/en/0xa9-improper-inventory-management/)
· CWE-1059 incomplete documentation.
· Was API9:2019 Improper Assets Management. 2025 home: **A02** (old/debug endpoints left
exposed) and **A06** (undocumented data flows).

You can't protect an endpoint you don't know is deployed. Two blind spots: **documentation**
(which hosts, versions and environments exist, who should reach them, when each retires) and
**data flow** (what sensitive data goes to which third party, and who approved it).

In a diff review this shows up as concrete code, not process: a new version mounted beside
the old one, a beta stage, docs left public, a new outbound integration.

## Read for

- **Old versions still mounted.** `/v1` beside `/v2` where `/v2` added a fix (rate limit,
  ownership check, field filtering) that `/v1` lacks. OWASP scenario #1: the rate limit lived
  in front of `api.` but not `beta.api.`, so password-reset tokens were brute-forced there.
  Ask: is the fix applied to every version still served?
- **Non-production deployments with production data** or production credentials; stages named
  `dev`, `test`, `beta`, `staging` in a prod template.
- **Debug and internal routes** shipped with the app: `/debug`, `/internal`, `/healthz` that
  dumps config, `/metrics` on the public listener.
- **Public API docs.** FastAPI serves `/docs`, `/redoc` and `/openapi.json` by default; Swagger
  UI on Express. OWASP: make documentation available only to those authorized to use the API.
  The opposite also matters: new routes missing from the OpenAPI spec.
- **New third-party data flows.** A diff that starts sending user data to an analytics, AI,
  enrichment or CRM API: what data, which fields, is it documented, does the partner get more
  than it needs (OWASP scenario #2: an integration that exposed friends' data too)?

## Grep for

No checker rule. By hand:

```bash
rg -n "['\"/]v[0-9]+['\"/]" --type py --type ts | rg -n 'route|router|prefix|app\.(use|get|post)|mount'
rg -n 'docs_url|redoc_url|openapi_url|swagger|SwaggerUI|swaggerUi|@fastify/swagger'
rg -n 'StageName|stage_name|stageName' --glob '*.{yaml,yml,json,tf,ts}'
rg -n 'DisableExecuteApiEndpoint|disable_execute_api_endpoint|disableExecuteApiEndpoint'
```

## Bad / good

```python
# bad (FastAPI): docs public in prod; v1 router still mounted without the v2 limiter
app = FastAPI()
app.include_router(v1.router, prefix='/v1')
app.include_router(v2.router, prefix='/v2', dependencies=[Depends(rate_limit)])


# good: docs only outside prod; v1 gets the same protections until it's removed on a date
IS_PROD = settings.env == 'prod'
app = FastAPI(
    docs_url=None if IS_PROD else '/docs',
    redoc_url=None,
    openapi_url=None if IS_PROD else '/openapi.json',
)
app.include_router(
    v1.router,
    prefix='/v1',
    dependencies=[Depends(rate_limit), Depends(sunset('2026-06-30'))],
)
app.include_router(v2.router, prefix='/v2', dependencies=[Depends(rate_limit)])
```

```ts
// bad (Express): Swagger UI and a debug route on the public app
app.use("/docs", swaggerUi.serve, swaggerUi.setup(spec));
app.get("/debug/config", (_req, res) => res.json(config));

// good: docs behind auth (or only in non-prod), no debug route in the build
if (process.env.STAGE !== "prod") app.use("/docs", requireAuth, swaggerUi.serve, swaggerUi.setup(spec));
```

## AWS (API Gateway + Lambda)

- **Stages.** Each REST API stage is a separately reachable deployment; an old stage keeps old
  code and old settings (no WAF, no throttling). List stages in the template; delete the ones
  that are retired.
- **Default endpoint.** With a custom domain, the `https://{id}.execute-api...` endpoint still
  works and may bypass a CloudFront/WAF in front of the domain. Set
  `DisableExecuteApiEndpoint: true`.
- **Function URLs.** A Lambda with a function URL is a second, often undocumented, way in;
  `AuthType: NONE` there is also API2.
- **Lambda versions and aliases** behind an API keep old code reachable if an integration
  points at them.
- **Inventory.** Tag APIs and stages (`env`, `owner`, `data-classification`); export the
  OpenAPI spec in CI so documentation is generated, not hand-written.

## OWASP prevention (condensed)

Inventory every API host (environment, network audience, version) and every integrated
service (role, data exchanged, sensitivity); document authentication, errors, redirects, rate
limits, CORS and every endpoint; generate docs from open standards in CI; docs only for
authorized users; protect every exposed version, not just the current one; no production data
in non-production deployments (or the same security if unavoidable); when a new version fixes
security, decide whether to backport or retire the old one.
