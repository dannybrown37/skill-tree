# Finding the evidence

All of this is *(ours)* unless linked. Read-only commands only.

## Where to look

| Source | Tells you | Watch out |
| --- | --- | --- |
| The user's words, pasted chat | What people saw, knew and tried, and when | Memory is unsure about times. Chat exports often use local time |
| `git log --date=iso-strict --format='%h %ad %cd %s' --since=2026-03-27T00:00:00Z --until=2026-03-30T00:00:00Z` | What changed before it broke, and the fix | `%ad` is when it was written, `%cd` when it was committed or rebased. Neither is the deploy. Give full times: git reads a bare date as that day at the current time, and misses commits |
| `git show <sha>`, `git show <sha>^:<path>` | The code as it was then | Read the version that was live, not today's |
| `gh pr view <n> --json title,body,mergedAt,files,comments,reviews`, `gh api repos/{owner}/{repo}/pulls/<n>/comments` | What reviewers knew, linked issues | Merge time is not deploy time. Comments on a line of code only come from the second command |
| `gh run list --created 2026-03-27..2026-03-30 --limit 200 --json databaseId,name,event,conclusion,createdAt,headSha`, `gh run view <id>` | Deploy and test times, whether a check was red or skipped | Times are UTC. Without `--created` you only get the newest 20 |
| Logs, alerts, error reports | First and last error, how many, first alert | The first *logged* error may come after the first real one |
| Config, alert rules, runbooks, tests | Which guard existed, and why it stayed quiet | No alert rule is a finding |
| Earlier postmortems, issues | [Incidents that rhyme](https://www.usenix.org/system/files/login/articles/login_spring17_09_lunney.pdf), and old actions never done | Say it plainly: "the same action is open in …" |

If `gh` is missing or not logged in, use what you have and name the gap. Don't fix the login.

## Build the timeline

1. Start [before the incident and work forward](https://postmortems.pagerduty.com/how_to_write/writing/),
   from the change that set it up. Working back from the end makes everything look obvious.
2. Mark these moments if you can: change went live, impact began, first signal, a person noticed,
   cause found, harm stopped, fully back. A missing one gets a `Missing:` line under the table.
3. [Facts only](https://postmortems.pagerduty.com/how_to_write/writing/): what happened, what people
   saw, what they did. Opinions go under causes.
4. [Explain any quiet gap](https://aws.amazon.com/blogs/mt/why-you-should-develop-a-correction-of-error-coe/)
   of more than about 15 minutes in the middle of the response, or mark it as missing.
5. Convert each time to one zone. If a source doesn't say its zone, ask, or write "zone assumed".
   Check for a clock change on that date.

A source is a pointer a colleague can follow: `commit a1b2c3d`, `PR #41`, `run 9917`,
`logs/api.log:212`, `chat, 14:07`. When a link holds an internal hostname, describe it instead.

## Impact in numbers

Look for each, and write `Missing:` for the ones that matter and aren't there:

- **How long** users were hurt. This [differs from how long the response took](https://postmortems.pagerduty.com/how_to_write/writing/).
- **How many** users, requests, orders or rows, and out of how many.
- **What they saw**: an error, a wrong number, nothing at all.
- **What is still wrong**: data to repair, people to tell.

Show the sum when you work a number out: "Estimate: 340 failed orders, from 412 errors in the log
less 72 retries". Counting log lines counts requests, not people.
