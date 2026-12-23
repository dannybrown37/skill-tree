# From output to impact

## The sentence

[Laszlo Bock's formula](https://www.linkedin.com/pulse/20140929001534-24454816-my-personal-formula-for-a-better-resume):
**accomplished X, as measured by Y, by doing Z**. Start with a verb, give the number, give
something to compare it with, then say how. It was written for resumes; the shape works here too.

| Output | Outcome |
| --- | --- |
| Added retries to the payment client | Cut failed payments from 2.1% to 0.3% of orders by adding retries with a stable key |
| Merged 23 PRs to the build | Brought the CI run from 19 to 6 minutes for all four teams by splitting the test job |
| Refactored the auth module | Let the mobile team add passkeys without touching our code, by putting auth behind one interface |

"12%" alone makes the reader ask "is that a lot?" Bock's fix is a baseline or a second unit:
"12% ($1.2M)". Use one only if the evidence has it.

## Grading a number

| Grade | Means | Write |
| --- | --- | --- |
| **measured** | A dashboard, benchmark, incident count or query result, with a source to link | The number, before and after, and the dates |
| **claimed** | Someone wrote it in a PR or issue, with no data behind it: "should be ~40% faster" | "expected ~40%, not yet confirmed", and list it under *Numbers to get* |
| **missing** | No number anywhere | The effect in words, and list it under *Numbers to get* |

- A benchmark on a laptop is measured, but not in production. Say which.
- Don't fill a gap with the number that is easy to find. The Google book calls this the
  [streetlight effect](https://abseil.io/resources/swe-book/html/ch07.html): start from the goal,
  then the sign that it was reached, then the metric. It also accepts that some signs can't be measured.
- Delivery metrics (lead time, deploy frequency) describe
  [an application or service and its team](https://dora.dev/guides/dora-metrics/), not one person.
  Use them for "the team's lead time fell after…", never as a personal score.

## Work with no number

Refactoring, better reviews and calmer on-call are
[the work most likely to be left out](https://jvns.ca/blog/brag-documents/). Evans' way to write it:
the goal, what was done towards it, and any effect seen, even an indirect one. An indirect effect
still needs a link: a follow-up PR that got simpler, an adopter, a thank-you in a thread.

## The person's part

- "We" hides the person and "I" can hide the team. Name both: "Led the design; Priya built the importer."
- [Evans](https://jvns.ca/blog/brag-documents/): don't make the work sound better than it is,
  "just make it sound exactly as good as it is".
- Authoring the PR proves "built". "Led" and "designed" need more: a design doc, the issue that
  split up the work, a decision in a thread.

## The four signals

What sets a staff-level case apart is the reach of the work, not its amount. The four rows are
ours; the questions come from Will Larson's
[promotion packet template](https://staffeng.com/guides/promo-packets/) and the pages linked below.

| Signal | Ask | Evidence that counts |
| --- | --- | --- |
| **Scope** | How many teams, users or systems did it touch? What made it complex? | Repos and teams in the linked PRs, a design doc others signed off |
| **Leverage** | Does it keep paying without this person? | Other repos using the tool, a pattern others copied, a manual step that is gone |
| **Quality** | What got safer, or stopped breaking? | Incidents before and after, a class of bug now caught in CI, a rollback path that was used |
| **Others enabled** | Who can do more because of them? | A teammate's first PR in an area, a review that changed a design, docs people link to |

- **Strength**: *strong* = linked evidence of the effect; *some* = linked evidence of the work,
  effect not shown; *none found* = nothing in what was read.
- [Glue work](https://noidea.dog/glue) (unblocking, onboarding, spotting gaps) needs artifacts that
  tell the story: "due to her work and her technical judgement, this thing happened". Credit it as
  leading when it was leading, not as helping.
- Finishing counts. [Value comes from finished projects](https://staffeng.com/guides/work-on-what-matters/),
  so getting someone's stuck project over the line is a real outcome.
- The same page warns about low-impact, high-visibility work ("preening") and easy, low-impact work
  ("snacking"). Don't lead with either, however good it looks.
- There is [more than one shape of staff engineer](https://staffeng.com/guides/staff-archetypes/).
  Someone who solves one hard problem need not look like a tech lead. If the company's ladder says
  what it wants, the ladder wins.

## Words to cut

"Spearheaded", "leveraged", "drove alignment", "significantly", "robust", "various". If the
sentence is empty without the word, it was empty before *(ours)*.
