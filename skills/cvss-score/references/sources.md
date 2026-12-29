# Sources

Read in December 2026. Re-check a page before relying on a number from it.

| Source | Used for |
| --- | --- |
| FIRST CVSS v4.0: [specification](https://www.first.org/cvss/v4.0/specification-document) 1.2, [user guide](https://www.first.org/cvss/v4.0/user-guide) 1.2, [FAQ](https://www.first.org/cvss/v4.0/faq), [examples](https://www.first.org/cvss/v4.0/examples) | Metric meanings, vector rules, score names, libraries, chains, scoring |
| FIRST CVSS v3.1: [specification](https://www.first.org/cvss/v3.1/specification-document), [user guide](https://www.first.org/cvss/v3.1/user-guide), [examples](https://www.first.org/cvss/v3.1/examples) | Equations, Scope, the differences |
| [FIRST v2 guide](https://www.first.org/cvss/v2/guide) | Explaining old vectors |
| FIRST's calculators: [v4.0 code](https://github.com/FIRSTdotorg/cvss-v4-calculator) (BSD-2-Clause), [v3.1](https://www.first.org/cvss/calculator/3.1), and the [v4.0 test vectors](https://github.com/FIRSTdotorg/cvss-resources) | The MacroVector table; checking the maths |
| EPSS: [FAQ](https://www.first.org/epss/faq), [using EPSS](https://www.first.org/epss/using-epss), [API](https://api.first.org/epss) | What EPSS says and doesn't; lookup |
| [CISA KEV](https://www.cisa.gov/known-exploited-vulnerabilities) and [its data](https://github.com/cisagov/kev-data) | What gets listed; lookup |
| [NVD news](https://nvd.nist.gov/general/news) | The wrong v4.0 numbers of April 2026 |
| Wunder and others, [Shedding Light on CVSS Scoring Inconsistencies](https://arxiv.org/abs/2308.15259), 2024 | How often scorers disagree |

NVD's own [CVSS](https://nvd.nist.gov/vuln-metrics/cvss) and API pages came back empty without a browser, so
nothing here rests on them. The lookup follows what NVD's API returned.

## How the maths was checked

v3.1 is written from the specification's equations. v4.0 follows FIRST's calculator step by step.

- v4.0: no difference on FIRST's 270 MacroVector scores, 419,904 base-and-threat scores, and 66,331
  reference vectors, invalid ones included. To repeat it, clone
  [cvss-resources](https://github.com/FIRSTdotorg/cvss-resources) and run
  `CVSS_RESOURCES=<clone> uv run pytest skills/cvss-score`. It has no licence file, so its data isn't copied here.
- v3.1: no difference from FIRST's calculator on 23,133 random vectors with all three metric groups.
- Always run: 300 random vectors with scores produced by the two FIRST calculators, and published examples.

## Where they disagree, and what we follow

| Question | Views | We follow |
| --- | --- | --- |
| CVE-2013-0375 in v4.0 | The user guide prints 5.1, and 4.9 with `MAV:A`. FIRST's calculator and test data give 5.3 for the first, and the calculator 5.1 for the second | The calculator: the specification names it as the reference |
| Self sign-up and `PR` | v4.0 calls how the attacker got an account out of scope, then says self-made accounts are generally no requirement. v3.1 is silent | `PR:N` when anyone can sign up, with `PR:L` shown beside it |
| Stored cross-site scripting | v4.0's FAQ says passive interaction. Survey answers split on whether it is interaction at all | FIRST |
| What to fix first | CVSS's FAQ calls CVSS, EPSS and SSVC complements. EPSS's FAQ is blunt about CVSS's lack of real-world testing | Use each for its own question, never as one number |
