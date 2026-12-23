---
name: deprecation-plan
description: "Plan how to retire something people may still use: a tool, API or endpoint, feature, flag, package, dependency, service or whole repo — \"how do we get rid of this\", \"plan the sunset of v1\", \"can we delete this safely\", \"who still uses this\", \"deprecate this package\", \"we want to drop this dependency\", \"archive this repo\". Finds every user with evidence, picks a migration path, and writes a short plan file: verdict, users, ASCII timeline with warnings and gates, removal checklist, rollback for each stage, and what to archive. Plans only; removes nothing. Not for cutting a big branch into PRs (skill-tree:split-pr), changing a live DynamoDB table, index or key (skill-tree:dynamodb-migrations), or designing the new thing that replaces it (skill-tree:design-doc)."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash, Write
---

# Deprecation Plan

Retire something without surprising anyone who still uses it. The output is one short plan file.
Write that file and nothing else: don't delete code, add warnings, archive a repo, revoke a key or
message anyone. The plan says who does those things and when.

Rules link the page they come from; [references/sources.md](references/sources.md) lists every
source with its caveats. Rules marked *(ours)* have no outside source.

## 1. What is going, and why?

- **Name the thing exactly**: which endpoint, package, flag or repo, and what stays. "The v1 orders
  API, not v2 and not the orders table."
- **Why now**: what keeping it costs. Old is not a reason:
  [age alone doesn't justify it](https://abseil.io/resources/swe-book/html/ch15.html#why_deprecatequestion_mark).
- **What replaces it**, or "nothing, the need is gone". Check that the replacement exists and is at
  least as stable: Kubernetes
  [won't deprecate a feature in favor of a less stable one](https://kubernetes.io/docs/reference/deprecation-policy/#deprecating-a-feature-or-behavior).

Look these up in the repo first. If something is missing, take the likely reading, label it an
assumption, and carry on.

## 2. Who uses it?

This step decides the rest. Work through [references/finding-users.md](references/finding-users.md):
code, config and CI, schedules, docs, traffic, data readers, people.

- Every user gets **evidence**: `file:line`, a log line with its date, a dependents list.
- **No search hits is not proof of no users.** Names built from strings, other repos, people's
  laptops and jobs that run once a quarter don't show up in grep. Say what you searched and what you
  could not see, and turn each blind spot into a check in the plan.
- Look at what users rely on, not only what was promised:
  [with enough users, every observable behavior is depended on by somebody](https://www.hyrumslaw.com/).
- Look downstream too: who reads the data, files or messages it produces?

## 3. Pick the verdict

| Verdict | When | Plan size |
| --- | --- | --- |
| **Delete now** | You can see every possible caller, there are none, and a revert brings it back | A few lines: evidence, checklist, rollback. No announcement, no waiting |
| **Retire** | It has users, or may have ones you can't see, and they have somewhere to go | The full plan |
| **Not yet** | The replacement lacks something a real user needs, or nobody owns the work | What must be true first, then the plan from that point |
| **Keep** | Leaving it costs less than moving everyone, or users have nowhere to go | One paragraph, plus how to stop new use |

Don't add ceremony to a small removal, and don't approve a big one because the user already
decided. A gap in the replacement goes in the verdict line, not in a footnote.

## 4. Path and timeline

Use [references/timeline.md](references/timeline.md) for the ways to migrate, how long to wait and
which warnings work where. The stages, skipping any that have no purpose here:

1. **Stop new use** first, so that
   [time is on your side](https://lethain.com/migrations/).
2. **Announce**: what goes, when, what to do instead, who to ask.
3. **Migrate**, hardest user first. The team removing it does as much of the work as it can.
4. **Brownout**: turn it off for a short, announced time to find the users you missed.
5. **Off, but reversible.** Wait for one full cycle of the slowest user.
6. **Delete**, then archive.

Each stage has a **gate**: a measured fact that must be true to go on ("0 calls in 35 days, which
covers one month-end run"). A date alone is not a gate. A gate that isn't met moves the date, or
someone named decides to break that user.

Name an **owner**. [Without one, a deprecation is unlikely to make progress](https://abseil.io/resources/swe-book/html/ch15.html#process_owners).
If you can't tell who it is, make it the first open question.

## 5. Removal, rollback, archive

Use [references/removal.md](references/removal.md). Keep only the lines that apply here, each
naming the real file, job, secret or resource you found.

- Turning off and deleting are separate steps, with time between them.
- Every stage has a rollback that names the action and how long it takes. Mark the
  **point of no return** and what must be backed up before it.

## 6. Write the plan

Save it where the user says; otherwise beside the repo's other plans, or
`docs/plans/retire-<name>.md`. Use real dates when you know the start date, otherwise `T+2w`. Keep
these headings in this order; **Delete now** and **Keep** use only the verdict, *Who uses it* and
whatever else has something to say.

**At most 100 lines, and 60 to 80 is better** *(ours)*: people follow a plan they can read in one
sitting. State each fact once. Gates go under the timeline, not in a second table; a step in the
checklist is not explained again in the text; the full migration guide is a task in the plan, not
part of it. If it runs over, cut the lines that would not change what anyone does, not the
headings: a section can be one line ("Git history is enough" under `## Archive`).

````markdown
# Retire <thing>

**Verdict**: Retire / Delete now / Not yet / Keep, and why, in one or two sentences.
**Owner**: name or "open". **Replacement**: X, or none.

## Who uses it
| User | Evidence | What they need | Moves to | Effort |
| --- | --- | --- | --- | --- |
| Billing nightly job | `jobs/bill.sh:14` | Order totals | `GET /v2/orders?fields=total` | small |

**Searched**: … **Could not see**: … and how the plan will find out.

## Timeline
```
Mar 2          Mar 16             May 4        May 18              Jun 22
  |--------------|------------------|------------|-------------------|
  stop new use   announce           brownout     OFF                 DELETE
  + warnings     + migrate          1h, then 24h (switch back: 5m)   (no way back)

gate:            guide published    all known    no reports in       0 calls for 35 days,
                                    users moved  both brownouts      backup restored once
```

## Warnings
Who hears it, where, when, and the exact text.

## Removal checklist
- [ ] …

## Rollback
| Stage | Sign of trouble | Undo | Time |
| --- | --- | --- | --- |

## Archive
What to keep, where, for how long, and who can read it. What to destroy.

## Open questions
Decisions only the owner can make. Max 5.
````

Before you finish, check:

- Is every user in the table also in the timeline, moved or knowingly broken?
- Does the wait before **Delete** cover the slowest schedule you found?
- Could the owner run the checklist without asking you what a line means?
- Is it under 100 lines? Count them.
- Did you invent a user, date, number or policy? Cut it, or label it an assumption.

Then reply in chat with the verdict, the timeline, the biggest risk, the open questions and the path
to the file. Don't draft public announcements beyond the short warning text and migration note.
