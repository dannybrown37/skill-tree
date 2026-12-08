# API Security Top 10: 2019 → 2023, and where each lands in the 2025 list

The [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/)
is a separate list from the web Top 10, not a replacement for it. Its
[release notes](https://owasp.org/API-Security/editions/2023/en/0x04-release-notes/) say it
"does not replace other TOP 10's", and that the call for data got no submissions, so the
ranking is expert judgement rather than incidence data.

Report an API review under the **API** IDs. The 2025 column is where the same finding would go
in a web Top 10 report, and which reference in `../` holds the shared bad/good code.

| 2019 | 2023 | 2025 home | What changed |
| --- | --- | --- | --- |
| API1 BOLA | **API1** Broken Object Level Authorization | A01 | Unchanged. IDOR by another name |
| API2 Broken User Authentication | **API2** Broken Authentication | A07 (A04 for JWT signature, weak hashing) | "User" dropped: service-to-service auth counts too |
| API3 Excessive Data Exposure + API6 Mass Assignment | **API3** Broken Object Property Level Authorization | A01 (read side) / A08 (mass assignment, CWE-915) | Merged on the root cause: no per-property authorization |
| API4 Lack of Resources & Rate Limiting | **API4** Unrestricted Resource Consumption | A06 | Emphasis moves from request rate to cost (SMS, email, compute, egress) |
| API5 BFLA | **API5** Broken Function Level Authorization | A01 | Unchanged |
| — | **API6** Unrestricted Access to Sensitive Business Flows | A06 | New. Automation abuse of a flow that works as coded (scalping, spam, referral farming) |
| — (A10:2021 in the web list) | **API7** Server Side Request Forgery | A01 (SSRF merged in for 2025) | New to the API list |
| API7 Security Misconfiguration | **API8** Security Misconfiguration | A02 (A10 for stack traces, A04 for missing TLS) | Down one |
| API9 Improper Assets Management | **API9** Improper Inventory Management | A02 / A06 | Renamed; adds third-party data-flow inventory |
| — | **API10** Unsafe Consumption of APIs | A05 (injection via partner data), A04 (no TLS), A10 (no timeout) | New. Trusting what a third-party API sends back |
| API8 Injection | dropped | A05 | Still real; report under A05 |
| API10 Insufficient Logging & Monitoring | dropped | A09 | Still real; report under A09 |

## References

| 2023 | Reference | Read especially for |
| --- | --- | --- |
| API1 Broken Object Level Authorization | [api1](api1-bola.md) | Every id-taking handler: query scoped to the caller? Batch ids, writes, list filters |
| API2 Broken Authentication | [api2](api2-broken-authentication.md) | Login/reset/OTP limits, GraphQL batching, tokens in URLs, re-auth for email change |
| API3 Broken Object Property Level Authorization | [api3](api3-bopla.md) | Whole-object responses (no `response_model`), bodies bound wholesale |
| API4 Unrestricted Resource Consumption | [api4](api4-resource-consumption.md) | Page-size caps, body limits, paid side effects (SMS/email/LLM), throttling |
| API5 Broken Function Level Authorization | [api5](api5-bfla.md) | Admin functions off `/admin`, method swaps, `ANY`, authorizer cache |
| API6 Unrestricted Access to Sensitive Business Flows | [api6](api6-business-flows.md) | Purchase, holds, sign-up credit, referrals: what stops a script |
| API7 Server Side Request Forgery | [api7](api7-ssrf.md) | Webhook tests, URL imports/previews, redirects, parser tricks |
| API8 Security Misconfiguration | [api8](api8-misconfiguration.md) | CORS, `Cache-Control: no-store`, error bodies, TLS policy, verbs |
| API9 Improper Inventory Management | [api9](api9-inventory.md) | `/v1` beside `/v2`, public `/docs`, old stages, default execute-api endpoint |
| API10 Unsafe Consumption of APIs | [api10](api10-unsafe-consumption.md) | Partner data into queries, no timeout, followed redirects, unsigned webhooks |

Load only the ones the code touches. Where an item overlaps a 2025 category, its file links
that reference for the shared code instead of repeating it.

## Checker rules by API risk

`skill-tree owasp-review --api` groups hits this way. Each hit also carries its 2025 category.

| API risk | Checker rules (leads) | Reading does the rest |
| --- | --- | --- |
| API1 | none | Every id-taking handler; [api1](api1-bola.md) |
| API2 | `APIGW-NO-AUTH`, `JWT-NO-VERIFY`, `SECRET-LITERAL`, `WEAK-HASH`, `WEAK-RANDOM` | Brute-force limits, re-auth on email change |
| API3 | `MASS-ASSIGNMENT` | Whole-object responses (`to_dict()`, no `response_model`) |
| API4 | repo NOTE: API Gateway with no throttling, usage plan or WAF rate rule | Page-size caps, body limits, GraphQL batching, paid side effects |
| API5 | none | Admin routes, method swaps, authorizer cache |
| API6 | none | Purchase, sign-up, referral, booking flows |
| API7 | `SSRF-USER-URL` | Webhook "test" calls, URL previews, imports |
| API8 | `CORS-WILDCARD`, `DEBUG-ENABLED`, `ERROR-DETAIL-LEAK`, `COOKIE-FLAGS`, `XXE-PARSER`, IAM/S3 rules, `ENCRYPTION-DISABLED`, `IMDSV1-ALLOWED` | `ANY` methods, `Cache-Control`, TLS policy |
| API9 | none | Old stages and versions, `/docs` in prod, default `execute-api` endpoint |
| API10 | `OUTBOUND-NO-TIMEOUT`, `HTTP-PLAINTEXT-URL`, `TLS-NO-VERIFY` | Unvalidated partner responses, followed redirects, webhook signatures |

Rules with no API risk (SQL/command injection, XSS, deserialization, supply chain, logging)
print under "Not in the API Top 10" with `--api`. Report them under their 2025 category in a
short trailing section; they're still findings.
