---
name: adr
description: "Record an architecture decision that has been made as a short file in docs/adr/NNNN-title.md — \"write an ADR for this\", \"record this decision\", \"document why we chose Postgres over Mongo\", \"we're replacing that decision, supersede the old ADR\", \"pull the decisions out of this chat into ADRs\". One page each: status, context, options considered, decision, consequences with the downsides. Follows the repo's existing ADR folder and format, links superseded records both ways, and says so when nothing in the chat is worth recording. Never invents a reason or an option nobody weighed. Not for working out a proposal before the decision is made (skill-tree:design-doc), or for saving where a session stands so another can pick it up (skill-tree:handoff)."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash, Write, Edit
---

# ADR

Write down one decision and why it was made, so that someone reading in two years neither
[accepts it blindly nor reverses it blindly](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions).
One decision per file, one page.

Rules link the page they come from; [references/sources.md](references/sources.md) lists every
source with its age and caveats. Rules marked *(ours)* have no outside source.

## Which document is this?

| | Written | Answers |
| --- | --- | --- |
| **adr** (this) | When a choice has been made | What did we choose, over what, and what does it cost us |
| `skill-tree:design-doc` | Before the choice, when it needs working out | What should we build, and is it a good idea |
| `skill-tree:handoff` | When a session ends | Where the work stands and what comes next |
| `skill-tree:domain-modeling` | While terms are being settled | What a word means in this project (`CONTEXT.md`) |

If the user is still weighing options, say so and offer the design doc (if that skill isn't
installed, offer to compare the options in chat). If they want the open question itself on record,
write the ADR as `proposed`.

## 1. Find the house style

Look before writing, anywhere in the repo and not only at the root: `docs/adr/`, `doc/adr/`,
`docs/decisions/`, `docs/architecture/decisions/`, the path inside a
[`.adr-dir`](https://github.com/npryce/adr-tools/blob/master/src/_adr_dir) file, a
`CONTEXT-MAP.md`, then grep for `Supersede` and `ADR-`. If parts of the repo keep their own
folders, use the one that owns the code being decided on.

- **Records exist** → use their folder, number width, headings and status words, even where they
  differ from this skill's template. Skim every title and status: you need the next number, and
  any record this decision replaces or depends on.
- **None exist** → create `docs/adr/` and use [references/template.md](references/template.md).
- **Number** = highest existing + 1. [Never reuse one](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions),
  and don't fill gaps: a gap may be a record on another branch *(ours)*.

## 2. Gather the decisions

**One decision named by the user**: take it from their words, plus the code, config or old ADR it
touches.

**From the current chat**: read it from the start and follow
[references/from-chat.md](references/from-chat.md). In short: a decision counts when *the user*
chose or agreed. Your own suggestion with no answer is not a decision. If a choice changed later
in the chat, only the last one counts; the earlier one becomes an option.

Then ask whether each is worth a record. It is when it
[affects structure, quality attributes, dependencies, interfaces or construction techniques](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions),
**and** it is costly to undo or would make a newcomer ask "why on earth?" *(ours)*. A name, a
formatting rule, a bug fix or a version bump is not.

- Harvesting a chat: skip what fails the test and list it as skipped. **Zero records is a valid result.**
- The user asked for this one by name: write it even if it looks small, and say so in one line.

## 3. Write it

Fill the template. What makes a record worth reading:

- **Title** names the choice, not the topic: "Use SQS for order events", not "Messaging" *(ours)*.
- **Context** is facts and the forces that pull against each other, in neutral words. A reader
  should see why this was hard.
- **Options considered** lists the ones really weighed, each with why it won or lost. Don't add a
  [dummy alternative](https://ozimmer.ch/practices/2023/04/03/ADRCreation.html) to look thorough.
  If only one was weighed, write "No other option was weighed."
- **Decision** opens with ["We will …"](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions), then the reason that settled it.
- **Consequences** has at least one real downside.
  [All upside is a free lunch coupon](https://ozimmer.ch/practices/2023/04/03/ADRCreation.html).
  You may add a downside that follows plainly from the choice; mark it "(not discussed)" *(ours)*.
- **Revisit when** names [the change that would reopen this](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html), if one was mentioned or is obvious
  (then mark it "(not discussed)" too). In a house style with no place for it, make it a bullet
  under the consequences, not a new heading.

**Never invent** a reason, a number, a date, a person or an option. When the *why* is missing,
look in the repo, then ask one short question. If nobody can answer, write "Reason not recorded."
A gap is honest; a made-up reason misleads every later reader.

**Status**: `accepted` when the user says it is decided or agreed,
[`proposed`](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions) when someone still has to agree. Don't promote a record to accepted yourself.

**Keep out**: secrets, customer data, private remarks from the chat, blame, and people's names
unless the house style lists deciders *(ours)*. Link to a design doc
[instead of copying it in](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record).

## 4. Supersede

An accepted record [is never rewritten](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html).
When a decision changes:

1. Write a **new** ADR. Its context says what changed since the old one. Under the status add
   `**Supersedes**: [0002](0002-title.md)`.
2. **[Only once the new one is `accepted`](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html)**, change the status line in the **old** file, and nothing
   else, to `superseded by [0007](0007-title.md)`.
   Leave its context, decision and consequences as they were, wrong guesses included.
   While the new one is `proposed`, the old decision is still in force: leave its file alone and
   write `**Would supersede**: [0002](0002-title.md)` in the new one.
3. If only part is replaced, keep the old one `accepted`, add `**Amended by**: [0007](…)` under
   its status, and say in the new one which part still holds *(ours)*.
4. Update an index or README that lists the records, if there is one. Search the docs for links to
   the old record and report them; don't edit them unasked.

These bold lines are for this skill's template. If the house style keeps status in YAML front
matter, change only the `status` value there and put the links in the body: a bold line inside
front matter breaks it.

Fixing a typo or a dead link is not a new decision. A `proposed` record can be edited freely.

If the new decision contradicts an accepted ADR the user did not mention, say so first in your
report. Supersede it only when the user clearly means to replace it; otherwise ask.

## 5. Check, then report

Re-read each file as a stranger to the chat. Does it stand alone, with no "as discussed"? Can
every reason be traced to the chat, the repo or a link? Does it fit on about a page?

Don't commit. Report most important first, by how costly the decision is to undo:

```markdown
**Recorded**: N decisions in docs/adr/ (or: nothing here needs an ADR, and why in one line)

| # | Decision | Status | File |
| --- | --- | --- | --- |
| 1 | Use SQS for order events, over Kafka | accepted, supersedes 0002 | docs/adr/0007-use-sqs-for-order-events.md |

**Left out**: one line each: what, and why (not decided / easy to undo / changed later)
**Please check**: gaps, "(not discussed)" lines, and conflicts with older records
```

Drop a line that would be empty, and drop the table when nothing was recorded.
