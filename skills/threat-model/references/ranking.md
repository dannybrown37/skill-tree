# Ranking, response and checking

## Risk

Rank by [likelihood and impact](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#threat-identification).
Use high / medium / low:
[OWASP's process page](https://owasp.org/www-community/Threat_Modeling_Process) prefers
qualitative values over a numeric model such as DREAD, to keep the ranking from getting overly
subjective. Its questions, grouped:

| | Pushes it up | Pushes it down |
| --- | --- | --- |
| **Likelihood** | Remote; no login needed; can be scripted | Needs physical access, a valid account, or luck |
| **Impact** | Full control or admin; secrets or personal data; reaches many other systems | One user's own data; short outage; easy to undo |

How we combine them *(ours)*:

| | Impact high | Impact medium | Impact low |
| --- | --- | --- | --- |
| **Likelihood high** | high | high | medium |
| **Likelihood medium** | high | medium | low |
| **Likelihood low** | medium | low | low |

- Order ties by cost: the cheaper fix first. The cheat sheet notes that likelihood times impact
  alone ignores the work to fix a problem.
- **A control the design never mentions counts as missing**: rank an internet-facing delete endpoint
  with no word about login as if it has none, and say "the plan does not say" in the row.
- If the rank hangs on an unknown *fact* instead (how sensitive the data is, who can reach it), give
  the lower rank and name what would raise it.
- "High" should mean "don't build it this way". If every row is high, rank again.
- Scale to the system. A one-person home app and a bank don't share a bar: ask what this owner
  would lose, and who would really bother.
- An unlikely threat with a nearly free fix is still worth a line
  ([SP 800-154 (draft), section 4.5](https://csrc.nist.gov/files/pubs/sp/800/154/ipd/docs/sp800_154_draft.pdf#page=23)).

## Response

Every threat gets one of four
([OWASP cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#response-and-mitigations)):

| Response | Means | Write down |
| --- | --- | --- |
| **Eliminate** | Remove the feature, field or component | What is lost |
| **Mitigate** | Make it less likely or less harmful | The requirement, and how to check it |
| **Transfer** | A vendor, insurer or contract carries it | Who owns what is left: transfer doesn't make the event less likely |
| **Accept** | Live with it | Who accepted it, why, and when to look again |

[SP 800-218 PW.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf#page=20)
asks for the response and the reason to be recorded and accepted exceptions to be re-evaluated
from time to time.

## Picking a fix

STRIDE points at the kind of control
([OWASP process](https://owasp.org/www-community/Threat_Modeling_Process), "Mitigation Techniques"):

| Threat | Kinds of fix |
| --- | --- |
| Spoofing | Authentication, protecting secrets, not storing them |
| Tampering | Authorization, hashes, MACs, signatures |
| Repudiation | Audit trails, timestamps, signatures |
| Information disclosure | Authorization, encryption, not storing it |
| Denial of service | Authentication, filtering, throttling, quotas |
| Elevation of privilege | Least privilege |

- Prefer the identity, logging and access systems already in use over a home-made one
  ([PW.1.3](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf#page=20)).
- Count what the fix costs. [SP 800-154 (draft), section 4.4](https://csrc.nist.gov/files/pubs/sp/800/154/ipd/docs/sp800_154_draft.pdf#page=21)
  calls it "far too simplistic" to add a control just because it lowers risk: it also costs money,
  usability and speed.
- Ask [two questions](https://learn.microsoft.com/en-us/archive/msdn-magazine/2006/november/uncover-security-design-flaws-using-the-stride-approach)
  of each fix: can it stop this threat, and would it really be used here?
- One fix that closes three threats beats three fixes. Say which rows it covers.

## How to check

The cheat sheet's last review question is whether the agreed mitigations
[can be tested](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#review-and-validation).
Write the check so it **fails today** if the fix is missing:

| Weak | Good |
| --- | --- |
| "Verify auth works" | Test: user B requests user A's export id → 404 |
| "Review IAM" | Policy simulator: the worker role is denied `s3:ListBucket` on `backups` |
| "Monitor for abuse" | Send 100 sign-ups in a minute from one IP → 429 after 10, alert fires |

Something that can't be checked is a wish. Rewrite the fix until it can be.

## Second look

[SP 800-218 PW.2.1](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf#page=21)
wants a qualified person who was not involved in the design, or automated checks, or both, to
review it. A model's output is a first draft of that review, not a sign-off: for high-stakes
systems (payments, health, many people's data), say that a person should go over it.
