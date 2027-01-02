---
name: web-perf-review
description: "Find why a web page is slow to load, jumps around or freezes when used, and prove the fix with numbers — \"why is this page slow\", \"review our web performance\", \"improve Lighthouse\", \"LCP / INP / CLS is bad\", \"the page freezes on a phone\", \"is our bundle too big\". Measures first, several runs on the same slowed-down phone, names the cause from a trace, changes one thing in a throwaway copy and measures again; a change smaller than the noise is not a win. Covers LCP by its parts, INP and long tasks, layout shift, render-blocking files, code splitting, images and fonts, caching and compression, third-party scripts, long lists, forced layout, repeated React renders and growing memory. Measures only local builds or sites the user owns. Returns a short ranked table: problem, file:line, why it matters, smallest fix, how to prove it. Read-only. Not slow SQL (sql-review), service workers and offline (pwa-review), pre-launch checks (site-launch) or a service failing under load (reliability-review)."
user-invocable: true
allowed-tools: Read, Grep, Glob, Bash, Write
---

# Web Performance Review

Measure, name the cause from a trace, change one thing, measure again.

```
build ─► measure ─► trace ─► one change, in a copy ─► measure both, in turns ─► table
             ▲                                                │
             └──────────── no clear change: drop it ──────────┘
```

Read-only: report, don't edit the user's files, unless they ask for the fixes afterwards. Cite the
links in `references/`, never a guessed one. [Sources](references/sources.md) says where they disagree.

## 1. Know the page and its size

Find the framework, the build and serve commands, who uses the page, and on what. Ask only if the
code can't say. Which page, and which tap or key, is slow? Take the user's words as the first lead.

Real-user numbers come first if the user has them (CrUX, Search Console, `web-vitals` logs). They say
**whether** there is a problem; lab runs say **why**. Never mix the two in one column.

## 2. Measure before reading for faults

Only a local build, or a site the user says is theirs. Never someone else's site.

Use a **production build**, never a dev server. Build in a copy, so the repo stays as it was:

```bash
copy=$(mktemp -d /tmp/perf.XXXXXX) && git ls-files -coz --exclude-standard | tar --null -T - -cf - | tar -xf - -C "$copy"
```

In a sandbox `$TMPDIR` may be read-only while `/tmp` itself is not: name `/tmp` outright, as above.
Serve it, then:

```bash
skill-tree web-perf-review http://localhost:4173/ --why                     # slow to load
skill-tree web-perf-review http://localhost:4173/ --why --click '#save'     # freezes on a tap
skill-tree web-perf-review http://localhost:4173/ --why --type '#search' ab # slow typing
```

If `skill-tree` isn't on `PATH`:
`"${CLAUDE_PLUGIN_ROOT:-${SKILL_TREE_DIR:-$HOME/projects/skill-tree}}/skills/web-perf-review/scripts/web-perf-review"`.

It needs Python 3.11 and a Chrome, and installs nothing. `--help` lists the rest. A load takes about 5
seconds, so a comparison takes a minute or two: give the command a 10-minute limit, or run it in the
background. Run one at a time. Read [measure](references/measure.md) before you trust a
number, and for what to do with no Chrome.

**Nothing can be measured?** Say so at the top, review from the code, and mark every row "not
measured". Never give a number you didn't get.

## 3. Read only what the numbers point at

| The numbers say | Open |
| --- | --- |
| Slow LCP or FCP, big files, a shift while loading | [loading](references/loading.md) |
| A long freeze, slow tap or key, slow scroll, a page that gets slower with time | [freezes](references/freezes.md) |
| All fine | Stop: section 6 |

Start with the largest part of the largest number. `--why` gives the function, file and line of each long
task. Find that line in the source. A guess from reading code is only a lead until a trace shows it.

## 4. Change one thing, and measure both

For each of the top findings, up to three: make a second copy, apply the smallest fix there, build it and
serve it on another port. Then run both in turns:

```bash
skill-tree web-perf-review http://localhost:4173/ http://localhost:4174/ --click '#save'
```

- **faster**: no run of one side overlaps the other. Report both medians and both spreads.
- **no clear change**: not a win, however good the medians look. Run again with `--runs 11`. Still
  unclear: drop the row, or keep it as low and say the gain could not be measured.
- One fix per comparison. Two together can hide that one of them did nothing.
- Look at the page after the fix. Faster with a broken screen or a lost feature is not a fix.

Stop only the servers you started, and delete your copies.

## 5. Try to break each finding

Drop the row if any of these is true:

- The trace doesn't show it. An inline function, a missing `memo` or a big loop is not a finding alone.
- The page already meets the targets on a slowed-down phone, and users don't complain.
- The local server causes it: no compression, no cache headers and no HTTP/2 are normal there. Check
  the real host's config first.
- The framework or host already does it: image components, route splitting, React Compiler, a CDN.
- The list, image or script is small and will stay small.
- The fix moves the time elsewhere: a smaller image behind a slow script draws no sooner.
- The fix costs more than it gives: a new dependency for 20 ms, or worse keyboard use or find-in-page.

## 6. Report

Answer the question first, in one or two lines. Then one table, at most **8 rows**, ranked by time saved
for real users × how many meet it. Use it even when the question is conversational.

```markdown
**Vite + React, ~2,000 rows, phone 4x slower, 5 runs each. Lab numbers.** Typing freezes because every
key redraws the whole table: #1.

| # | Sev | Problem | Where | Why it matters | Smallest fix | How to prove it |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | high | Each key sorts and redraws all rows | `src/Table.tsx:41` | 610 ms (560-690) from key to screen | Keep the search text in `SearchBox`, pass rows as `children` ([why](https://react.dev/reference/react/memo)) | Same page, `--type '#q' ab`: 610 (560-690) → 90 (80-110) ms |
```

- **high**: most users wait or meet a freeze on a main page: LCP over 4 s, a tap over 500 ms, CLS over 0.25.
- **medium**: over the [good limits](https://web.dev/articles/vitals): LCP 2.5 s, tap 200 ms, CLS 0.1.
- **low**: real and measured, but inside the limits. Leave it out if the table is full.

These limits are for the slowest quarter of real visits. In a lab run they are a guide, not a pass.

Below the table, only what applies:

- **Where the time goes**, for a slow load: LCP's four parts, before and after, such as "first byte 40,
  wait to start 2,200, download 600, wait to be drawn 300 ms". For a slow tap: its three parts.
- **Measured**: the exact command, screen, slowdown, runs, Chrome version, and any warning it printed.
- **Lab only**: what these runs can't show: real INP, real networks and phones, repeat visits, ads,
  signed-in pages. Name the one real-user number worth collecting.
- **Tried, no clear change**: each with its numbers. This saves the next person the work.
- **Already sound**, with `file:line`, and **Handed off**, one line each.

If nothing is wrong, say "nothing worth fixing", give the numbers that show it, and leave the table out.
A Lighthouse score of 100 is not a goal: [its own docs](https://developer.chrome.com/docs/lighthouse/performance/performance-scoring)
don't expect it.
