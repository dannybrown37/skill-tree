# Template

Keep these headings and this order. The notes in angle brackets are for you: none of them, and no
empty heading, may reach the saved file. If a section has nothing to say, say why in one line.

````markdown
# <The change, in a few plain words>

Status: draft · <YYYY-MM-DD>

**In short**: <the problem in one sentence. The pick in one sentence.>

## Problem

<What goes wrong today, for whom, how often, with `file:line` or a link. What happens if we do
nothing. No solution here.>

## Goals

- <An outcome you could check: "an export of 50,000 rows finishes", not "better exports".>

## Non-goals

- <Something a reader could fairly expect, and why it is left out.>

## Today and proposed

```
<Two small diagrams, or one with the new parts marked.>
```

<Two or three sentences on what moves, plus what happens when the new part fails.>

## Options

| | A: <name> | B: <name> | C: <name> |
| --- | --- | --- | --- |
| How it works | | | |
| <Goal or limit 1> | | | |
| <Goal or limit 2> | | | |
| Work, and what we run afterwards | | | |
| Main cost | | | |
| Hard to undo? | | | |

## Pick

**<Option>**, because <the one or two rows above that decided it>.

- We give up: <the real cost of this option>.
- Not <other option>: <one line each>.
- We would change our mind if: <a fact someone could check>.

## Risks

| Risk | How we would notice | What we do |
| --- | --- | --- |

## Rollout

1. <Step. How we know it worked. How to go back.>

## Open questions

- <Question. Who can answer. What we assume until then. Needed before: start / launch.>

## Assumptions

- <What we took as true without proof, and what changes if it is wrong.>
````

## Notes on the sections

- **Problem** gets the most care. Rust's template calls motivation
  [one of the most important sections](https://github.com/rust-lang/rfcs/blob/master/0000-template.md#motivation)
  and also asks what the impact is of not doing this.
- **Goals** should tell you later
  [whether the change succeeded](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md#goals).
- **Non-goals** are not goals turned around ("must not crash"). They are
  [things that could be goals but are left out on purpose](https://www.industrialempathy.com/posts/design-docs-at-google/#goals-and-non-goals).
- **Two options?** Drop column C. Don't invent a third to fill the table.
- **Security, privacy, monitoring**: Google's template asks every design to
  [consider them](https://abseil.io/resources/swe-book/html/ch10.html#design_docs). Give each one
  a line under Risks when the change touches it. Leave it out when it doesn't.

## Diagrams

A picture of
[the system in its surroundings](https://www.industrialempathy.com/posts/design-docs-at-google/#system-context-diagram)
helps readers place the change. Use plain ASCII so it reads in a terminal, a diff and an editor.
The rest of this section is ours.

- Draw the flow the choice is about, not the whole system. Up to about 8 boxes, under 90 columns.
- Label arrows with what moves along them. Point them the way the data goes.
- Mark new parts with `*`. Use the names the code uses.
- Show the failure path when the design adds one.

```
Today
  [Browser] ──GET /export──► (API) ──all rows──► =Postgres=
                               └─ request dies at 30 s

Proposed (* = new)
  [Browser] ──POST /exports──► (API) ──job──► =Queue=* ──► (Worker)* ──rows──► =Bucket=*
      ▲                                                        │ fails 3 times
      └────────────── email with link ◄── on success           ▼
                                                         =Failed jobs=* ──► alert
```
