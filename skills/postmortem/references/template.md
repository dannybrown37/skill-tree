# Template

Use this when the repo has no postmortems yet. If it has some, copy their shape, and still keep the
rules on sources, blame and gaps. If their heading says "Root cause", list the several causes under it.

File: `docs/postmortems/YYYY-MM-DD-short-title.md`. The parts come from
[Google's example](https://sre.google/sre-book/example-postmortem/); the source column follows
[PagerDuty](https://postmortems.pagerduty.com/how_to_write/writing/).

## Full

```markdown
# <What users saw>, YYYY-MM-DD

**Status**: draft | reviewed. **Times**: UTC.

## Summary

Three or four sentences that stand alone: what broke, for whom, how long, what stopped it, what changes.

## Impact

- **How long**: 
- **Who and how many**: 
- **What they saw**: 
- **Still wrong**: 

## Timeline

| Time (UTC) | What happened | Source |
| --- | --- | --- |

## How it was found

Who or what noticed first, how long after it began, and what would have noticed sooner.

## Causes

Each was needed; none was enough alone.

1. **<Short label>.** What was true, and how we know.

## What went well

## What went badly

## Where we got lucky

## Actions

| # | Action | Type | Priority | Owner | Due | Done when |
| --- | --- | --- | --- | --- | --- | --- |
```

- **Title** says what users saw, not the technical cause.
- **Write the summary [last](https://aws.amazon.com/blogs/mt/why-you-should-develop-a-correction-of-error-coe/)**, put it first.
- **Where we got lucky**: what kept it from being worse and that nobody planned. Each entry hints at a
  missing guard. If you found none, write "Nothing found in the evidence".
- **Priority**: the repo's own levels, or P0 (it will likely come back without this), P1 (it may),
  P2 (helps at the edges). When users were hurt,
  [at least one action is P0 or P1](https://www.usenix.org/system/files/login/articles/login_spring17_09_lunney.pdf).
- **Type**: prevent, detect, limit harm.

## Half page

Same header, then one line each for *what happened*, *impact* and *how it was found*, three or four
timeline lines with sources, two or more causes, and one or two actions in the table. Leave out the
other headings, but add a line if something went notably well, badly or by luck.

## A filled example (invented)

```markdown
# Bookings showed the wrong day, 2026-03-29

**Status**: draft. **Times**: UTC.

## Summary

For 9 hours 20 minutes, new bookings made in the web app were saved one day early. 61 bookings were
affected. Turning off the new date picker stopped it, and a script corrected the saved rows. A test
at the clock change and a check on saved dates will stop or catch it next time.

## Impact

- **How long**: 9 h 20 min, 01:00 to 10:20.
- **Who and how many**: 61 of 74 bookings made in that time; the other 13 came by phone (`repair.log:3`).
- **What they saw**: the right date on screen, the wrong one in the email.
- **Still wrong**: Missing: whether anyone travelled on the wrong day. Support could tell us.

## Timeline

| Time (UTC) | What happened | Source |
| --- | --- | --- |
| 03-27 15:12 | New date picker goes live | run 5120 |
| 03-29 01:00 | Clocks change. First booking saved a day early | `repair.log:4` |
| 08:45 | A customer reports a wrong email | support ticket, 08:45 |
| 10:05 | On-call engineer links it to the picker | chat, 10:05 |
| 10:20 | Picker turned off. New bookings are right | run 5131 |

## How it was found

By a customer, 7 h 45 min after it began. Nothing compares the date shown with the date saved.

## Causes

Each was needed; none was enough alone.

1. **Dates were saved as midnight, using that day's clock offset.** Once the clocks had changed, that
   is 23:00 the day before in UTC (PR #88).
2. **The tests run on one fixed date in January**, so they never cross a clock change (`dates.test.ts:9`).
3. **Nothing checks a booking after it is saved**, so the first signal was a customer.

## What went well

- The picker was behind a switch, so turning it off took one minute.

## What went badly

- 80 minutes went by between the report and the link to the picker. The ticket did not name the page.

## Where we got lucky

- It was a Sunday morning, with about a tenth of the usual bookings (`stats.csv:12`).

## Actions

| # | Action | Type | Priority | Owner | Due | Done when |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Save booking dates without a time | prevent | P0 | web lead | 2026-04-03 | The column is a date and the picker is back on |
| 2 | Run the date tests on both clock-change days | prevent | P1 | web lead | to decide | CI fails when PR #88 is put back |
| 3 | Compare the shown and saved date on each booking, and alert on a mismatch | detect | P1 | to decide | to decide | A test booking with a wrong date raises the alert |
```
