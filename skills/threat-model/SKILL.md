---
name: threat-model
description: "Find the security and privacy risks in a design, plan, RFC or existing system before code is written — \"threat model this\", \"what could go wrong security-wise with this plan\", \"is this design safe to build\", \"where are the trust boundaries\", \"run STRIDE on this\", \"LINDDUN / privacy threats\", \"who could abuse this feature\". Draws an ASCII data-flow diagram with trust boundaries, walks STRIDE per element (LINDDUN when personal data is involved), and returns a short ranked table: threat, where, who, impact, fix, how to check. Read-only. For code that already exists (a diff, a repo, IDOR/injection hunting, the OWASP Top 10) use skill-tree:owasp-review; for non-security planning use skill-tree:grill-for-planning."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash
---

# Threat Model

Find what can go wrong in a design while it is still cheap to change, and say what to do about
the few things that matter. Read-only: report in chat, and write a file only if the user asks.

The four steps are the
[Threat Modeling Manifesto](https://www.threatmodelingmanifesto.org/)'s four questions: what are
we working on, what can go wrong, what are we going to do about it, did we do a good enough job.
Rules link the page they come from; [references/sources.md](references/sources.md) lists every
source with its age and caveats. Rules marked *(ours)* have no outside source.

## Which review is this?

| | Input | Answers |
| --- | --- | --- |
| **threat-model** (this) | A design, plan, RFC, or the shape of a running system | Which flows and trust decisions are risky, before or regardless of code |
| `skill-tree:owasp-review` | Code and IaC: a diff or a repo | Which lines are vulnerable, by OWASP category |
| `skill-tree:adversarial-review` | A finished diff | Proof that one thing breaks |

For an existing app, stay at the level of components, flows and trust. Threat modeling
[complements code review rather than replacing it](https://owasp.org/www-community/Threat_Modeling_Process):
end by naming the one or two components that deserve an `owasp-review` first, and don't hunt for
line-level bugs here.

## 1. What are we building?

Read the whole design, plus what it leans on (the repo's security rules, the config or IaC it
names, an earlier threat model). For an existing app with no design, build the picture from entry
points, deploy config and data stores. Then, using [references/modeling.md](references/modeling.md):

1. **Scope**, one or two sentences: what is in, what is out.
2. **Diagram** in ASCII: external entities, processes, data stores, flows, and **trust
   boundaries**. Number every flow that crosses a boundary (`F1`, `F2`…); the table cites them.
3. **What is worth protecting**: the few data types, credentials and abilities at stake.
4. **Assumptions**: what the design does not say and you had to fill in. Look up what you can in
   the repo. Don't stop to ask: pick the likely reading, label it, and say which threats depend on it.

The diagram is the step to get right
([Microsoft](https://learn.microsoft.com/en-us/archive/msdn-magazine/2006/november/uncover-security-design-flaws-using-the-stride-approach)):
every store needs a reader and a writer, and every flow starts or ends at a process. If one
diagram is crowded, draw an overview plus a zoom on the risky part.

## 2. What can go wrong?

Walk the model, not a generic list. Boundary-crossing flows first, then stores and processes.

- **STRIDE per element**, with the prompts in [references/threats.md](references/threats.md).
- **Abuse of valid features**: each workflow out of order, repeated, at the same time, or by the
  wrong insider. STRIDE misses most of these.
- **Privacy**, when the system holds data about people: LINDDUN, in
  [references/privacy.md](references/privacy.md). Skip it and say so when it doesn't.

[Don't add techniques only to look comprehensive](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#choosing-a-threat-modeling-technique).

A candidate becomes a threat only when you can write it as **who does what, through which flow,
and gets what**. Then test it against the design:

- **Already handled** by a control the design states → it goes under *Already covered*, not in the table.
- **The design is silent** → keep it, worded "the plan does not say…". Silence is not proof of a hole.
- **Relies on something the attacker already has** (root on the box, the user's unlocked laptop)
  → drop it, unless the design turns that into *more* access than they had.

## 3. What do we do about it?

Rank and respond with [references/ranking.md](references/ranking.md):

- **Risk** = likelihood and impact, each high / medium / low, combined with the grid there (low ×
  medium is *low*, not medium). Words, not scores: invented numbers look more certain than they are.
- **Response** for every threat: mitigate, eliminate, transfer or accept. Consider **eliminate**
  first; dropping a feature or a field often beats guarding it. Accepting is the owner's call, so
  *recommend* it and name who decides.
- **Fix** is a change to *this* design, small enough to become a ticket: "bind the pairing code to
  the listener that issued it", not "use strong authentication". Give the smallest fix that closes
  the threat; extra hardening goes under *Also considered*.
- **How to check** is a test or command that fails if the fix is missing.

## 4. Did we do a good job?

Before reporting, check your own model:

- Does the diagram match the design, including the parts nobody wrote about (backups, logs, admin
  access, CI, the third party's dashboard)?
- Did each boundary-crossing flow get looked at? Name any you skipped.
- Does each top threat name a real flow *and* survive the controls the design already has?
  Re-read the relevant section once more: a threat the design answers in another paragraph is the
  most common mistake. *(ours)*
- Would the owner change the plan because of each row? If not, it belongs in *Also considered*.

## 5. Report

Keep this order and these headings. **At most 5 rows in the table, fewer is fine** *(ours)*: a
long list hides the one that matters.

```markdown
**Verdict**: one or two sentences: safe to build as is / build after fixing #1 and #2 / rethink X.

### What we are building
Scope line, ASCII diagram, assumptions.

### Top threats
| # | Risk | Threat | Where | Who | Impact | Fix | How to check |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | high (likely medium, impact high) | Reset link is reusable, so an old email opens the account (S) | F2, plan §3 "Reset" | Anyone who can read the mailbox | Full account takeover | **Mitigate**: single use, 15 min expiry | Test: second use of a link → 410 |

### Also considered
- One line each: lower risks worth knowing, with a suggested response. Max 5.

### Already covered
- Controls the design gets right, and the threat each one stops. Max 5.

### Open questions and limits
- Decisions only the owner can make, and what was not modeled.
```

- **Where** is a flow id plus the design's section or `file:line`. **Who** is a concrete actor
  (anonymous caller, paying user of another tenant, stolen phone, the vendor), never "attacker".
- **Fix** starts with the response word: Mitigate, Eliminate, Transfer or Accept (for Accept, who decides).
- Tag the threat with its STRIDE letter or LINDDUN type. Keep a cell to about 25 words *(ours)*.
- A sound design is a valid result. Say "nothing here should block the build", keep the table to
  what is real (zero rows is fine), and don't promote small things to fill it.
- Say what this can't show: a threat model reviews the plan, not whether the code follows it.
- If the user wants to keep it, offer to save it next to the design, and to redo it when a flow, a
  boundary or a third party changes
  ([SP 800-218 PW.1.2](https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-218.pdf#page=20)
  asks for risks, responses and reasons to be tracked over the software's life).
