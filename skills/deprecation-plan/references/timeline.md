# Migration path, timing and warnings

## Ways to migrate

| Path | Use when | Watch out for |
| --- | --- | --- |
| **You do it for them** | You can edit every caller | Usually the fastest. Larson: [automate the easy 90%, then finish the long tail yourself](https://lethain.com/migrations/) |
| **Old calls new** (adapter, alias, redirect) | Same behavior behind a new name | The old name lives on until someone removes it. Give it a date too |
| **Side by side**: [expand, migrate, contract](https://martinfowler.com/bliki/ParallelChange.html) | The interface changes shape, callers move one by one | Skipping the last step leaves you [worse off than you started](https://martinfowler.com/bliki/ParallelChange.html) |
| **Piece by piece**: [strangler fig](https://martinfowler.com/bliki/StranglerFigApplication.html) | A big system with parts that can move alone | Temporary glue code. Worth it, but list it for removal |
| **No replacement** | The need is gone | Say so plainly and offer an export of the user's data |

Give the replacement's gaps an answer before you announce: build it, offer a workaround, or decide
with that user that they lose it. Prefer a migration step that is
[incremental and reversible](https://lethain.com/migrations/).

## Hope or deadline?

- **Advisory**: a nudge with no date. It
  [slightly slows new use and rarely moves anyone](https://abseil.io/resources/swe-book/html/ch15.html#advisory_deprecation).
  Fine when keeping the old thing is cheap. Python calls this
  [soft deprecation](https://peps.python.org/pep-0387/#soft-deprecation): documented, still tested,
  no removal planned.
- **Compulsory**: a date, someone allowed to enforce it, and
  [people assigned to help users move](https://abseil.io/resources/swe-book/html/ch15.html#compulsory_deprecation).
  Without the help it is an unfunded order.

Say in the plan which one this is. If it is advisory, don't draw a removal date.

## How long to wait

These are what others promise, not laws. An existing contract, SLA or published policy wins; look
for one first.

| Who uses it | Start from | Source |
| --- | --- | --- |
| Only code you can edit | As long as the edits take, plus one cycle of the slowest job | *(ours)* |
| Other teams inside | 1 to 3 months, over at least one of their planning rounds | *(ours)* |
| Users of a library | At least one minor release with the warning, then remove in a major | [SemVer](https://semver.org/#how-should-i-handle-deprecating-functionality) |
| Users of a stable CLI | 12 months or 2 releases, whichever is longer | [Kubernetes rule 5a](https://kubernetes.io/docs/reference/deprecation-policy/#deprecating-a-flag-or-cli) |
| Users of a language or platform | 2 years at least, 5 preferred | [PEP 387](https://peps.python.org/pep-0387/#basic-policy-for-backwards-compatibility) |

- Shorter is right for a security hole or something already broken. Say that this is why.
- The wait must cover the slowest user: a job that runs each quarter needs more than a quarter. *(ours)*
- Avoid dates near a holiday, a month-end close or a freeze, and don't turn things off on a
  Friday. *(ours)*
- Organizations can only absorb
  [so many deprecations at once](https://abseil.io/resources/swe-book/html/ch15.html#why_deprecatequestion_mark).
  Check what else is moving.

## Warnings that work

A warning must be [actionable and relevant](https://abseil.io/resources/swe-book/html/ch15.html#deprecation_warnings):
it says what to do next, and it shows up when the reader can do it. Text to copy:

> `statpull sync` is deprecated and stops working on 2027-06-22. Use `metrics sync` instead:
> <link to the guide>. Questions: <owner or channel>.

| Where | How | Know this |
| --- | --- | --- |
| HTTP API | [`Deprecation: @1688169599`](https://www.rfc-editor.org/rfc/rfc9745.html#section-2.1), [`Sunset: Sun, 30 Jun 2024 23:59:59 GMT`](https://www.rfc-editor.org/rfc/rfc8594.html#section-3), `Link: <guide>; rel="deprecation"` | Two date formats: a Unix time with `@`, and an HTTP date. Sunset must not be earlier than Deprecation. Clients that ignore the headers see nothing, so also contact them |
| Python | `warnings.warn(msg, DeprecationWarning, stacklevel=2)`, and [`@deprecated`](https://peps.python.org/pep-0387/#making-incompatible-changes) for type checkers | [Hidden by default outside `__main__`](https://docs.python.org/3/library/warnings.html). For end users, print to stderr |
| CLI | One line on stderr on each use | Never on stdout, where it breaks scripts that parse the output *(ours)* |
| npm | [`npm deprecate <pkg> "<message>"`](https://docs.npmjs.com/deprecating-and-undeprecating-packages-or-package-versions) | Shown on install. An empty message undoes it |
| PyPI | A last release whose description explains it, then [archive the project](https://blog.pypi.org/posts/2025-01-30-archival/) | Archived packages still install. Archiving can be undone |
| Code you own | A lint rule or CI check that fails on **new** uses | [Without it you migrate the same users again and again](https://abseil.io/resources/swe-book/html/ch15.html#preventing_backsliding) |

Send direct messages well before the date, again before each brownout, and once when it is off.
Say the same date everywhere.

## Brownouts

Turn it off on purpose, for a short time, and see who notices. GitHub did this before it dropped
passwords for Git: [two days, two three-hour windows each, the last about two weeks before the end](https://github.blog/security/application-security/token-authentication-requirements-for-git-operations/).

- A brownout is an outage. If a contract or policy promises notice, it waits out that notice too,
  unless the promise or the user allows it. *(ours)*
- Announce each window. Start short, get longer, and cover different hours and weekdays.
- Fail the way the real removal will fail, with an error that links to the guide.
- Have the off switch ready to flip back, and someone watching.
- Skip it when you can already see and edit every caller, or when a failure could lose data or hurt
  someone. Use logs and direct contact there. *(ours)*
- A brownout only finds users who were active during the window. It doesn't replace the long wait.
