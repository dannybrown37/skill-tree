# From severity to urgency

Base says how bad the hole is in general. These steps say what it means here. FIRST leaves
[Threat and Environmental metrics to whoever runs the system](https://www.first.org/cvss/v4.0/specification-document),
not to the vendor.

## 1. Are we affected?

Before any metric: is the affected version installed, and is the broken code reached? Check the lockfile
and the call sites. Not affected: say so with the evidence and stop.

## 2. Threat (`E`): is anyone attacking it?

| v4.0 | When | v3.1 near match |
| --- | --- | --- |
| `E:A` | Attacks reported, or a ready-made tool exists (a Metasploit module counts) | `E:H` or `E:F` |
| `E:P` | Proof-of-concept code is public, no attacks or easy tools known | `E:P` |
| `E:U` | You looked, and found neither | `E:U` |
| leave out | You couldn't look. Scored as if attacked | leave out |

- **On KEV means `E:A`.** Not on KEV proves nothing: CISA also requires a CVE id and a clear fix, and
  [doesn't count public exploit code](https://www.cisa.gov/known-exploited-vulnerabilities) as exploitation.
- **EPSS is not evidence for `E`** *(ours)*: it is a forecast, and `E` is about what has been seen.
- **A hole in your own private code** is `E:U` by the letter, which lowers the score a lot. If the attack
  is one simple request, attackers need no public exploit, so lead with `CVSS-B` and show `CVSS-BT` beside it
  *(ours)*.
- v3.1 also has `RL` (is there a fix?) and `RC` (how sure is the report?). v4.0 dropped both.

## 3. Environmental: our system

- **How much we'd mind**: `CR`, `IR`, `AR` as `H`, `M` or `L`. Take them from what the system holds, not from
  the hole. [FIRST's guide](https://www.first.org/cvss/v4.0/user-guide) suggests `CR:H` for the most sensitive
  data or stored credentials, `IR:H` for money or personal data, `AR:H` if it must be back within a day and
  has no spare. In v4.0, leaving them out already means `H`; in v3.1 it means `M`.
- **What is different here**: `M` plus a base metric replaces that answer. Cut off from the internet: `MAV:A`.
  Runs with few rights: lower `MVC/MVI/MVA`. A web application firewall: `MAC:H`, if you have seen it block
  this attack *(ours)*. Someone could be badly hurt: `MSI:S` or `MSA:S`.
- These can also raise a score: an admin page with login switched off is `MPR:N`.
- Each needs evidence such as a deployment file, a network rule, or the user's word. A control nobody can
  point to doesn't count.

## 4. EPSS and KEV: public CVEs only

`cvss-score --cve ID` looks up both. Give the date.

- **[KEV](https://www.cisa.gov/known-exploited-vulnerabilities)** is a record: this was exploited.
- **[EPSS](https://www.first.org/epss/faq)** is a forecast: the chance of seeing exploitation in the next 30
  days. Most CVEs sit near zero, so give the percentile too. It knows nothing about your system or the damage.
- **On KEV beats a low EPSS.** [FIRST's advice](https://www.first.org/epss/using-epss) is to treat a listed hole
  as actively exploited whatever its EPSS.
- **Never multiply or average CVSS and EPSS.** FIRST calls the result meaningless.

If a source couldn't be reached, write "not looked up". Don't use what you remember: both change daily.

## 5. Say what to do first

In this order *(ours)*:

1. Affected, reachable by attackers, and on KEV or under attack: now.
2. Affected and reachable, Critical or High for us, or EPSS well above most CVEs: next.
3. Affected but not reachable, or Low or Medium for us: with normal updates.
4. Not affected: record why.

Say which step applies and which fact put it there. A personal app and a hospital can rightly differ on the
same CVE.

## When published scores differ

Vendor (CNA), CISA (ADP) and NVD scores can each be right: they may cover the vendor's product, or software in
general. [FIRST's FAQ](https://www.first.org/cvss/v4.0/faq) says to compare who scored what, and why.

- Compare metric by metric, not number by number, and only within one CVSS version.
- Prefer the score for the product you run, then answer again from the advisory where they split.
- Check the number against its vector (the tool does). In April 2026
  [NVD found about 4,500 records](https://nvd.nist.gov/general/news) whose v4.0 number was wrong.
