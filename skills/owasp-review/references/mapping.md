# 2017 → 2021 → 2025 mapping

Report findings under the **2025** category. Use this table when someone (or a ticket, scanner,
or audit) names a 2017 or 2021 category, and for the older items that lost their own slot but are
still real risks.

Sources: [2025 introduction](https://top10.owasp.org/2025/0x00_2025-Introduction/) ("two new
categories and one consolidation"), [2021 introduction](https://top10.owasp.org/2021/A00_2021_Introduction/)
("three new categories, four categories with naming and scoping changes, and some
consolidation"), [2017 list](https://owasp.org/www-project-top-ten/2017/Top_10).

| 2017 | 2021 | 2025 | What happened |
| --- | --- | --- | --- |
| A5 Broken Access Control | A01 Broken Access Control | **A01** Broken Access Control | #1 since 2021; 2025 rolls SSRF in |
| — | A10 Server-Side Request Forgery | **A01** Broken Access Control | New in 2021 (community survey); merged into A01 in 2025 (CWE-918) |
| A6 Security Misconfiguration | A05 Security Misconfiguration | **A02** Security Misconfiguration | Up from #5 to #2 |
| A4 XML External Entities (XXE) | A05 Security Misconfiguration | **A02** Security Misconfiguration | Folded into misconfiguration in 2021; 2025 still maps CWE-611 and CWE-776 here |
| A9 Using Components with Known Vulnerabilities | A06 Vulnerable and Outdated Components | **A03** Software Supply Chain Failures | 2025 widens it to build systems, CI/CD and distribution |
| A3 Sensitive Data Exposure | A02 Cryptographic Failures | **A04** Cryptographic Failures | Renamed in 2021 to the root cause; down to #4 |
| A1 Injection | A03 Injection | **A05** Injection | Down to #5 |
| A7 Cross-Site Scripting (XSS) | A03 Injection | **A05** Injection | Merged into Injection in 2021 (CWE-79) |
| — | A04 Insecure Design | **A06** Insecure Design | New in 2021; down to #6 |
| A2 Broken Authentication | A07 Identification and Authentication Failures | **A07** Authentication Failures | Renamed twice |
| A8 Insecure Deserialization | A08 Software and Data Integrity Failures | **A08** Software or Data Integrity Failures | Merged in 2021 (CWE-502); "and" → "or" in 2025 |
| A10 Insufficient Logging & Monitoring | A09 Security Logging and Monitoring Failures | **A09** Security Logging and Alerting Failures | 2025 rename stresses alerting |
| — | — | **A10** Mishandling of Exceptional Conditions | New in 2025: fail-open, error leaks, unhandled exceptions |

Nothing from 2017 or 2021 was dropped. Every item above is still in scope; it just reports under
its 2025 home.

## Older items that are still real risks

Each lives as a note in its 2025 reference file.

- **XXE (A4:2017)** → [a02-security-misconfiguration.md](a02-security-misconfiguration.md).
  [A4:2017 page](https://owasp.org/www-project-top-ten/2017/A4_2017-XML_External_Entities_(XXE)):
  `file:///etc/passwd` exfiltration, internal network probing, `file:///dev/random` DoS.
- **Insecure Deserialization (A8:2017)** → [a08-integrity-failures.md](a08-integrity-failures.md).
  [A8:2017 page](https://owasp.org/www-project-top-ten/2017/A8_2017-Insecure_Deserialization):
  the only safe pattern is not accepting serialized objects from untrusted sources, or
  formats that allow only primitive types.
- **XSS (A7:2017)** → [a05-injection.md](a05-injection.md). Still the CWE with the most CVEs in
  the 2025 data (over 30k).
- **SSRF (A10:2021)** → [a01-broken-access-control.md](a01-broken-access-control.md). The cloud
  metadata endpoint makes it the most AWS-relevant item on the list.
- **Sensitive Data Exposure (A3:2017)** → [a04-cryptographic-failures.md](a04-cryptographic-failures.md),
  and for secrets in logs [a09-logging-alerting.md](a09-logging-alerting.md).
