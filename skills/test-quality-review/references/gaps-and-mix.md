# What's untested, and is it the right kind of test?

## Rank gaps by risk, not by count

For each promise the code makes that no test checks, ask two things: what breaks for whom, and how
likely someone is to break it. Google weighs [business impact, how often the code changes, and how long
it will live](https://testing.googleblog.com/2020/08/code-coverage-best-practices.html). In order *(ours)*:

1. Money, deleting or overwriting data, who may see or do what, sending things to people
2. Code with bug fixes and no test for the bug: `git log --oneline --grep='fix' -- <path>`
3. Branches and parsing that change often: `git log --since='6 months ago' --name-only --format= | sort | uniq -c | sort -rn | head -20`
4. Everything else. Usually leave it out.

## Edges worth a look

Take the few that fit the code. Don't list them all.

| Input or event | Cases |
| --- | --- |
| Limits | One below, **at**, one above |
| Collections | Empty, one, many, duplicates, over a page |
| Text | Empty, spaces, non-English letters, very long |
| Numbers | Zero, negative, rounding, a string from a form |
| Time | Month end, leap day, clock change, another zone |
| Missing | `None`, `null`, `undefined`, absent key |
| Access | Signed out, signed in as someone else, wrong role |
| [Dependency fails](https://abseil.io/resources/swe-book/html/ch11.html#the_beyonceacutesemicolon_rule) | Timeout, error reply, half finished, the same message twice |

For an error path check the **result**: the right error to the caller, nothing half saved, no charge.

A row needs a test to add, in one line: the input and the expected result. If the code has no tests at
all, don't list every gap. Name the first three tests to write, and why those.

## Coverage: a torch, not a grade

- Use it to [find code nothing runs](https://martinfowler.com/bliki/TestCoverage.html), then judge
  whether that worries you. Run it in the copy if the tool is installed; branch coverage over line coverage.
- Covered doesn't mean checked. A break in a covered line that survives is the best evidence there is.
- Don't report a percentage as a problem, and don't propose a target. If the user asks for a number,
  Google's [60 acceptable, 75 commendable, 90 exemplary](https://testing.googleblog.com/2020/08/code-coverage-best-practices.html)
  is a guide, with more value in covering changed lines than old ones. Floors in CI belong to `skill-tree:repo-audit`.

## Is it the right size?

Sort by [what the test needs, not what it is called](https://abseil.io/resources/swe-book/html/ch11.html#test_size):

- **Small**: one process, no network, no sleep. Temporary files are fine here *(ours; Google says no disk)*.
- **Medium**: one machine: a local database, a browser against localhost.
- **Large**: anything that leaves the machine.

Use the smallest size that can still show the bug:

- **Too big**: a browser test for each case of a price rule. Test the rule small; keep one journey.
- **Too small**: SQL, serialising, routing or config tested only against mocks. The bug lives in the
  joint, so one medium test beats ten small ones.
- **Missing joint**: both sides tested against their own mocks and never together.

Don't argue from a ratio. The [pyramid](https://martinfowler.com/bliki/TestPyramid.html) rests on big tests
being slow and brittle; if yours are fast and steady, they are fine, and
[much of the shape debate is about what "unit" means](https://martinfowler.com/articles/2021-test-shapes.html).
