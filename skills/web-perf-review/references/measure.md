# Measure so that the number means something

## Hold everything still but one thing

- **Same page, same data, same build type.** Made-up data in the amount a real user has. A list with 10
  rows never freezes.
- **Same slowdown.** The script uses Lighthouse's
  [phone settings](https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md): 412 px wide,
  processor 4x slower, slow 4G. "4x" is relative to this computer, so numbers from two computers don't compare.
  On a fast desktop a mid-range phone may be nearer 6x to 10x.
- **Same quiet computer.** One measuring run at a time, and no build or test suite beside it. Other work on
  the machine is a [high-impact source of noise](https://github.com/GoogleChrome/lighthouse/blob/main/docs/variability.md).
- **Before and after in turns.** All of one and then all of the other lets a warming laptop look like a
  slower page. Two addresses in one command do this for you.
- **Production mode.** Dev servers send unbundled, unminified files, and React's Strict Mode
  [renders twice](https://react.dev/reference/react/useMemo) there.

## Is it a real change?

Report the **median and the lowest-highest**, never one run and never the best run.
Lighthouse's docs call the median of 5 runs
[twice as stable](https://github.com/GoogleChrome/lighthouse/blob/main/docs/variability.md) as one.

| The script says | Means |
| --- | --- |
| `faster` / `slower` | The ranges don't touch. By luck alone that happens in under 1% of 5-against-5 comparisons |
| `no clear change` | They touch. Not a win yet, whatever the medians say |
| `too few runs` | Under 5 a side: with 3 against 3, luck does it 1 time in 10 |

This rule is ours, and strict on purpose. It misses small real gains, so `no clear change` is not proof of no
change: more runs can settle it, but they also widen the ranges. If 11 runs can't show it, users won't feel it.

- The table has many rows, so one lone `faster` can be luck. Believe the row your fix should move.
- Compare the page with itself once if numbers look odd. `faster` there means the set-up is unsteady.
- Bytes don't vary. For "is our bundle too big", sizes need one run, but only a time says whether it matters.

## What each lab number can't tell you

| Number | Know this |
| --- | --- |
| First byte | From a local server it says nothing about the real host, and slow 4G's delay shows up in later rows |
| LCP | The [biggest element differs](https://web.dev/articles/lab-and-field-data-differences) by screen, sign-in and where a link lands |
| TBT, longest freeze | Stand-ins for INP while loading. A page can have a good TBT and a bad INP |
| Slowest tap or key | One scripted tap on a quiet page. Real INP is the [worst or nearly worst](https://web.dev/articles/inp) tap of a whole visit |
| CLS | Only what moved in this run. Shifts on scroll or after a slow reply need a script that does that |
| Files sent | A plain local server doesn't compress. Look at the unpacked size and the host's config |

**Real-user numbers**: [CrUX](https://developer.chrome.com/docs/crux/methodology) covers only public pages
with enough Chrome visitors, over 28 days, at the 75th percentile. PageSpeed Insights may show the whole
site when one page has too few visits. Small or private apps need the
[`web-vitals`](https://github.com/GoogleChrome/web-vitals) library, whose attribution build also says which
element or tap was slow. If lab and real users disagree,
[real users win](https://web.dev/articles/lab-and-field-data-differences).

## Reading `--why`

Two extra runs with the recorder on. Their times are longer: use them for the cause, never in the table.

```
610 ms freeze, in use, at 4120 ms: layout 430, script 150, paint 30
  layout forced by script: 420 ms in 60 goes, measureRows /assets/index.js:210
  functions, ms:
    38 own, 590 in all: onClick /assets/index.js:188
```

- **script** is highest: work in your code or a library. "In all" finds your function; "own" finds the hot loop.
- **layout** or **style** is highest: too many elements, or layout forced from script.
- **other** is highest: often parsing, or work Chrome doesn't name.
- Names are single letters? Build the copy without minifying (Vite: `--minify false`) for this step only.
  Take the numbers for the table from the normal build.
- Code "not run in this visit" may still be needed by other taps. It is a lead for splitting, not dead code.

## Comparing two copies

Give each its own folder and port. Install once, then copy `node_modules` with `cp -a`; a link would let one
build's cache leak into the other. For a static site, `python3 -m http.server 4173 -d <folder>` is enough. Wait until
the port answers before you measure.

## When the script can't run

- **No Chrome**: `npx playwright install chromium` downloads one. Ask first, then set `CHROME_PATH`.
- **Chrome's sandbox can't start** (containers, agent sandboxes): `--no-sandbox`, for the user's own page only.
- **`socket() failed`** in a sandbox: full Chrome can't run there. `npx playwright install chromium` also downloads
  `chrome-headless-shell`, which can. Point `CHROME_PATH` at it. Use the same program for both sides.
- **Page needs a sign-in**: the script can't do that. Use a local test user or made-up data that skips it, or ask
  the user for a trace: DevTools, Performance, Slow 4G and 4x slowdown, record, do the slow thing, save.
  A trace can hold private page content, so ask for made-up data and don't attach it anywhere.
- **Lighthouse** is fine for a list of ideas: `npx lighthouse <url>`. Run it 5 times. Its default throttling is
  [worked out, not played back](https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md), so its
  trace won't match its numbers.
