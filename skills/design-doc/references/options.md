# Options and trade-offs

[Alternatives considered](https://www.industrialempathy.com/posts/design-docs-at-google/#alternatives-considered)
is one of the most important parts of a design doc: it shows why the pick is best for these goals,
and answers the reader who is already thinking "why not just…". Writing down why an idea lost also
[stops people from raising it again later](https://peps.python.org/pep-0001/#what-belongs-in-a-successful-pep).

## Finding real options

Try these, then keep the two or three that could meet the goals *(ours)*:

- **The smallest change** to what is there: a setting, an index, a limit, a page size.
- **What the repo already does** for a similar problem. Reusing it means nothing new to run.
- **The usual answer** an experienced engineer would reach for first.
- **Buy or borrow**: a feature of a service or library the project already uses.
- **Do nothing**: what it costs always goes under Problem. It gets a column only when it is a
  serious choice.

An option is a straw man if nobody would argue for it, if it plainly misses a goal, or if it is
the pick with one part done badly. Drop it, or mention it in one line. Two sizes of the same idea
("Redis" and "bigger Redis") are one option.

## Judging them

- Take the rows from the goals and the real limits: the team's size, what is already running,
  the deadline. Leave out rows where every option scores the same.
- Write facts in the cells, not marks. "Adds a second service to deploy" helps a reader; "medium
  complexity" doesn't.
- Give [strong and weak points](https://abseil.io/resources/swe-book/html/ch10.html#design_docs)
  for each one. If the pick has no weak point, you haven't found it yet.
- Count the running cost, not only the building: what can now break at night, and who fixes it?
- Fit the size of the answer to the size of the problem. Ten users don't need a queue. *(ours)*

## How hard is it to undo?

Many choices are
[two-way doors](https://www.aboutamazon.com/news/company-news/2016-letter-to-shareholders):
if you are wrong, you go back. Those need less proof and a quicker decision. Spend the page on the
choices that are hard to reverse. These usually are *(ours)*:

- a data format or schema once real data is written in it
- a public API, URL or event that others depend on
- deleting data, or moving it to a new owner
- a contract, or a vendor that holds your data

If two options are close, prefer the one that is easier to undo, and say that is why.

## Making the pick

- Pick one. "It depends" passes the work back to the reader. If the pick truly turns on a missing
  fact, pick under a stated assumption and say what the other answer would lead to.
- Point to the rows that decided it. If the reasons aren't in the table, the table has the wrong rows.
- Say why someone might [not want to do this](https://github.com/rust-lang/rfcs/blob/master/0000-template.md#drawbacks).
- If a short trial would settle it, say so.
  ["I tried it out and it works"](https://www.industrialempathy.com/posts/design-docs-at-google/#when-not-to-write-a-design-doc.)
  is one of the best arguments there is. Name what the trial would measure.
- If the user already favors an option, weigh it like the others. Say so when it loses.
