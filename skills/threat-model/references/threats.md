# Threats: what can go wrong?

## STRIDE per element

[Microsoft's definitions](https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats)
and the [per-element chart](https://learn.microsoft.com/en-us/archive/msdn-magazine/2006/november/uncover-security-design-flaws-using-the-stride-approach)
(its Figure 5):

| Element | S | T | R | I | D | E |
| --- | --- | --- | --- | --- | --- | --- |
| External entity | x | | x | | | |
| Process | x | x | x | x | x | x |
| Data store | | x | | x | x | |
| Data flow | | x | | x | x | |

The chart is a prompt, not a form to fill in. Ask the questions, keep the ones with a real answer,
and spend time by exposure: a flow from the internet deserves more than one inside a single host.
Don't worry about the exact letter. The questions below are ours, shaped for design docs.

**Spoofing** (breaks authentication)
- How does each side of this flow prove who it is? Both sides: can someone pose as *our* server,
  webhook sender or OAuth app?
- What happens if the token, cookie or link leaks? How long does it live, and who can revoke it?
- Are reset, recovery and pairing as strong as login?

**Tampering** (breaks integrity)
- Which values does the client choose that the server should (price, role, tenant, file path)?
- Can a message be replayed or reordered? Is there an id, a timestamp, a signature?
- Who can write to this store besides the app: CI, staff, another service?

**Repudiation** (breaks accountability)
- For money, access changes and deletes: could we show who did it?
- Can the person who acted also edit the log?

**Information disclosure** (breaks confidentiality)
- Who can read this store, its backups, its logs and its error reports?
- Does a response, error or timing reveal that a record exists?
- What does the third party on this flow get, and does it need all of it?

**Denial of service** (breaks availability)
- What is unbounded: size, rate, concurrency, cost per call, retries?
- Can a stranger lock a real user out, or run up the bill?
- What happens when the dependency is down: fail open or closed?

**Elevation of privilege** (breaks authorization)
- Where exactly is "may this user do this to *this* record" decided? One place, or every caller?
- What else can this process's credentials do if it is taken over?
- Does untrusted content reach something that executes or acts: a shell, a template, a parser, an
  LLM with tools?

## Abuse of valid features

The [OWASP cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#choosing-a-threat-modeling-technique)
suggests abuse cases for business rules: actions performed out of order, repeatedly, concurrently,
or for an unintended outcome. For each main workflow, try:

- skip a step, or go back after the last one
- do it twice, or twice at once (double refund, two redemptions of one code)
- do it 10,000 times from a script
- do it as someone who should have lost access (left the team, cancelled, revoked device)
- use it against another user (invite spam, reporting, sharing a link)

Accidents count too: [SP 800-154 (draft), section 2.1.2.2](https://csrc.nist.gov/files/pubs/sp/800/154/ipd/docs/sp800_154_draft.pdf#page=10)
treats a mistake that exposes data as an attack, because the harm is the same.

## Multi-step attacks

When one outcome would be a disaster (all customers' data, production credentials), work back from
it with a small [attack tree](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#choosing-a-threat-modeling-technique):
the goal at the top, the ways to reach it below. One goal, one tree.

```
Read every tenant's files
├─ get the service role key
│  ├─ from CI logs
│  └─ from the worker's env after a parser bug
└─ guess a share link
   └─ ids are sequential   <- cheapest path, fix first
```

Parts that are safe alone can be unsafe joined: combining systems
[often breaks an assumption one of them made](https://learn.microsoft.com/en-us/archive/msdn-magazine/2006/november/uncover-security-design-flaws-using-the-stride-approach).
A service built for a private network and now put on the internet is the classic case.

## Who

Name a real actor, with what they already hold. Choose the ones this system has: anonymous
internet, a normal user, a user of another tenant, a former member, someone with a stolen
device or session, staff or support, a compromised vendor or dependency, and an honest user
making a mistake.
