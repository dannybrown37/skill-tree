---
name: design-doc
description: "Write a one-page design doc or RFC for a change, before the code — \"write a design doc for this\", \"draft an RFC\", \"write up the options and trade-offs for X\", \"I need a design proposal the team can review\". Reads the code first and asks only what the code can't answer. Covers problem, goals and non-goals, 2-3 real options with trade-offs, the pick and why, ASCII flow diagrams, risks, rollout and rollback, open questions. Saves to docs/design/ in the target repo. Not for an interview that shapes a vague idea (skill-tree:grill-for-planning), security risks in a design (skill-tree:threat-model), recording one decision already made (skill-tree:adr), or a build-ready spec of settled work (skill-tree:to-spec)."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash, Write, Edit, WebFetch
---

# Design Doc

Write one page that lets a busy reader agree or disagree with a choice while it is still cheap to
change. The trade-offs are the point: a doc that only says how it will be built is
[an implementation manual](https://www.industrialempathy.com/posts/design-docs-at-google/#when-not-to-write-a-design-doc.),
not a design doc.

Rules link the page they come from; [references/sources.md](references/sources.md) lists every
source with its age and caveats. Rules marked *(ours)* have no outside source.

## Which document is this?

| | When | Gives you |
| --- | --- | --- |
| `skill-tree:grill-for-planning` | The idea is still vague | An interview, no file |
| **design-doc** (this) | The problem is known, the answer is not agreed | One page: options, pick, risks, rollout |
| `skill-tree:threat-model` | A design exists, is it safe? | Ranked security and privacy threats |
| `skill-tree:adr` | One decision is made | A short record of it |
| `skill-tree:to-spec` | Everything is settled | A build-ready spec |

```
request ─► read the code ─► is there a real choice? ──no──► say so, write nothing
                                     │ yes
                                     ▼
              would an answer only the user has flip the pick?
                    │ yes                           │ no
                    ▼                               ▼
              ask, max 3, once ──────────► options ─► pick ─► write ─► check ─► report
```

## 1. Read before you ask

Look up everything the repo can tell you: how it works today, who calls it, the limits it runs
under, earlier design docs and ADRs, how it is deployed and rolled back. Keep a `file:line` for
each fact you will use. Check outside facts (a quota, a price, a library feature) on the vendor's
page and link it. If you can't check one, mark it as an assumption.

If the code contradicts the request ("our queue drops jobs", but there is no queue), say so
first. The doc has to start from what is true.

## 2. Is there a real choice?

Look for a second approach that a sensible engineer on this team would argue for.

- **None**: the change is small, or obvious, or the repo already sets the pattern.
  [Skip the doc](https://www.industrialempathy.com/posts/design-docs-at-google/#when-not-to-write-a-design-doc.)
  and **write no file**, even if one was asked for. Say why in two or three sentences, name the
  files to change, and offer to write the doc anyway if the user knows of a choice you can't see.
- **The choice is made** and only needs recording: point to `skill-tree:adr`.
- **The problem itself is unclear**: point to `skill-tree:grill-for-planning`.
- **More than one independent choice**: write about the one that is hardest to undo, and list the
  others under open questions. *(ours)*

## 3. Ask only what the code can't answer

Ask before writing only when all three hold *(ours)*:

1. The answer lives in someone's head: a deadline, a budget, a promise to a customer, expected growth.
2. It would change the pick.
3. There is no safe default.

Ask at most three questions, all in one message, each with the answer you would assume. In
Claude Code, `AskUserQuestion` works well; elsewhere, use a numbered list. Then stop and wait.

Everything else becomes a labelled assumption, and you keep going. If the user said "just write
it" or can't reply, assume and go. Never ask for something you could have looked up.

## 4. Weigh the options

Use [references/options.md](references/options.md). In short:

- Two or three options, each one able to meet the goals. No straw men.
- Judge them all by the same few things, taken from the goals.
- Every option has a real cost, including the one you pick. Keep the table's *Main cost* row and
  fill it for each option; a gain goes in the goal rows.
- Pick one. Say what tipped it, what you give up, and what fact would change your mind.

## 5. Write the page

Copy the shape in [references/template.md](references/template.md): same headings, same order.
Use [references/rollout.md](references/rollout.md) for risks and rollout.

- **One page**: at most 700 words, not counting diagrams *(ours)*.
  [A mini design doc of 1-3 pages](https://www.industrialempathy.com/posts/design-docs-at-google/#the-length-of-a-design-doc)
  has the same steps as a long one, only tighter. If it won't fit, the change is probably two docs.
- **Plain words, short sentences.** The reader knows software, not this corner of it.
- **Facts carry a source**: a `file:line`, a link, or the word "assumption". Never invent a
  number. "Unknown, measure first" is a good answer.
- **Little or no code.**
  [Don't paste full schemas or interfaces](https://www.industrialempathy.com/posts/design-docs-at-google/#apis);
  they go stale. Show only the part the choice turns on.
- **No names or personal data** taken from git or config. Use roles ("the on-call engineer").

Save to `docs/design/<short-name>.md` in the target repo, creating the folder if needed, unless
the user names another place. If a doc for this change is already there, read it and update it;
never overwrite a different one. Write only the doc: no code changes, no git commands that change
anything.

## 6. Check it

Re-read the saved file as someone who disagrees with it:

- Can they state the problem and the pick after the first few lines?
- Would a fan of a losing option say it was described fairly?
- Does the pick meet every goal? If it misses one, does the doc say so?
- Does the diagram match the text and the code? Open each `file:line` again.
- Does every step of the rollout say how to go back, or say plainly that you can't?
- Is it within 700 words? Count them:
  `awk '/^```/{f=!f;next} !f' docs/design/<short-name>.md | tr -d '|' | wc -w`

Cut anything that would not change a reader's mind.

## 7. Report

In chat, keep it short:

- The path of the file.
- The pick, in one sentence, and the main thing it gives up.
- The assumptions that would flip the pick if they are wrong.
- The open questions that need an answer before work starts, and who can answer.

If the design handles personal data, money, logins or a new outside service, suggest
`skill-tree:threat-model` on the saved file. Once the pick is agreed, `skill-tree:adr` can record it.
