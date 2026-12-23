# Labels, ranks and the verdict

## Format

[Conventional Comments](https://conventionalcomments.org/#format): one label, optional decorations
in parentheses, a subject, then a blank line and the discussion.

```text
**<label> (<decoration>):** <subject>

<discussion: why, and what to do next>
```

Labels matter because
[authors may read every unlabelled comment as mandatory](https://google.github.io/eng-practices/review/reviewer/comments.html#label-comment-severity).
If the team has its own prefixes ("Nit:", "Optional:"), use those and keep the ranks.

## Which label

| Label | Use it for | Rank |
| --- | --- | --- |
| `issue` | A specific problem you have confirmed. Pair it with a suggestion | Must-fix |
| `todo` | Small and trivial, but necessary | Must-fix |
| `chore` | A process step needed before merge (changelog, sign-off). Link the process | Must-fix |
| `question` | A concern you are not sure about | Must-fix if the answer decides the merge, else should |
| `suggestion` | An improvement: say what, and why it is better | Should |
| `thought` | An idea for later. Never blocks | Nit |
| `nitpick` | Trivial and preference-based. Never blocks | Nit |
| `note` | Something the reader should know. Never blocks | Nit |
| `praise` | Something you sincerely like. Never false praise | Praise |

Definitions are from [the label list](https://conventionalcomments.org/#labels); the rank column is
*(ours)*. An `issue` you would merge anyway is `issue (non-blocking)` and ranks as should.

**Decorations**: always write `(blocking)` or `(non-blocking)`, except on praise *(ours)*, since
teams differ on the default. Add at most one more when it helps, such as `(non-blocking, test)`. The site
warns that [a long list hurts readability](https://conventionalcomments.org/#decorations).

## Rank by harm, not by effort

*(ours)*

- **Must-fix**: wrong results, lost or leaked data, a crash on input that will really happen, a
  broken promise to callers, no way back after deploy, or the change does not do what it says.
- A missing test is must-fix when the untested part is risky and would fail silently. Otherwise should.
- Slow code is must-fix only when you can say at what real size it hurts.
- A one-character fix can be must-fix, and a big refactor idea can be a nit.
- If more than about three things are must-fix, look for the one cause behind them, or say that the
  change needs a conversation instead of a longer list.

## Verdict

| Verdict | When |
| --- | --- |
| **Approve** | Nothing the author needs to act on |
| **Approve with comments** | Only non-blocking comments left. [Say that they are optional](https://google.github.io/eng-practices/review/reviewer/speed.html#lgtm-with-comments), so the author isn't left guessing |
| **Request changes** | At least one must-fix. Name it, so the author knows what "done" is |

GitLab gives the same advice:
[when only non-blocking suggestions remain, move the change on](https://docs.gitlab.com/development/code_review/#reviewing-a-merge-request).
If the user was asked to review only part of the PR, [name the part](https://google.github.io/eng-practices/review/reviewer/looking-for.html#every-line-exceptions) in the summary.

## Suggested changes

A fenced block tagged `suggestion` becomes a button that commits the change.

- **GitHub**: the block replaces the lines the comment is attached to, so tell the user which lines
  to select. Keep the indentation and include every replaced line.
- **GitLab**: the tag carries a line range,
  [`suggestion:-0+0`](https://docs.gitlab.com/user/project/merge_requests/reviews/suggestions/),
  counted from the commented line.
- Don't suggest code you have not checked against the rest of the file. A one-click fix that breaks
  the build costs trust.
- [Two or three code examples a round](https://mtlynch.io/human-code-reviews-1/#be-generous-with-code-examples)
  is plenty. Beyond that you are writing the author's change for them; use a sentence.
