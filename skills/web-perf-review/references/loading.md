# Slow to load, or jumps while loading

## Split LCP before fixing it

[Every LCP](https://web.dev/articles/optimize-lcp) is four parts that add up to the whole. Fix the largest.

```
open ──first byte──►──wait to start download──►──download──►──wait to be drawn──► LCP
         server          found too late?          too big?      held back by CSS or script?
```

| Largest part | Usual causes | Smallest fix |
| --- | --- | --- |
| First byte | Redirects, no CDN cache, slow server work | Remove [redirects](https://web.dev/articles/optimize-ttfb); add `Server-Timing` to see inside. Slow query: `sql-review` |
| Wait to start download | Image set by script or CSS, `loading="lazy"` or `data-src` on the main image, low priority | Real `<img src>` in the HTML, not lazy, [`fetchpriority="high"`](https://web.dev/articles/fetch-priority) on that one image. From CSS: `<link rel="preload" as="image">` |
| Download | Image far larger than its box, old format, many files at once | Right size with `srcset` and `sizes`, WebP or AVIF |
| Wait to be drawn | CSS or script in `<head>`, page built by script, element hidden until script runs, long task | `defer`, less CSS, HTML from the server or the build step |

- Aim for most of the time in the first byte and the download, and under about 10% in each wait.
- **Fix the waits first.** A smaller image often just [moves time into the last part](https://web.dev/articles/optimize-lcp).
- Text LCP has no download part. Then look at fonts, blocking files and script.
- `fetchpriority="high"` on many images is the same as on none.

## Files that hold back the first paint

The script lists them as "holds back the first paint".

- A plain `<script src>` in `<head>` blocks. Use `defer`; `async` for scripts that stand alone. `type="module"`
  already defers, so it isn't a finding.
- CSS blocks, and should, up to a point. Cut unused rules, or split by page or `media`. Inlining the needed CSS is
  [advanced and easy to get wrong](https://developer.chrome.com/docs/performance/insights/render-blocking):
  try the rest first.
- `@import` in CSS makes a chain: the second file is found only after the first arrives.

## Too much script

Cost is twofold: download, then parse and run on the main thread. The second hurts phones more.

1. Look at the biggest files and "script not run in this visit". Then find what is inside: the bundler's own report
   (`npx vite-bundle-visualizer`, `webpack-bundle-analyzer`, `next build` output), in the copy.
2. **Remove**: a library used for one function, two versions of one package, polyfills for old browsers.
3. **Split** what most visits don't need: routes, editors, charts, maps, dialogs.

   ```jsx
   const Chart = lazy(() => import('./Chart'))   // top level, never inside a component
   <Suspense fallback={<ChartSpace />}><Chart /></Suspense>
   ```

   Declared [inside a component](https://react.dev/reference/react/lazy) it loses its state on each render.
   Give the fallback the chart's size, or the split adds a layout shift.
4. Don't split what the first screen needs, and don't make dozens of tiny files: each one is found late.

One file that imports everything (`import * as icons`, a barrel `index.ts`) can defeat tree shaking. Check the built
size before and after; don't assume.

## Images and fonts

- `width` and `height` on every `<img>`, so the browser [keeps the space](https://web.dev/articles/optimize-cls).
- `loading="lazy"` only [below the first screen](https://web.dev/articles/browser-level-image-lazy-loading). About 16% of
  pages [lazy-load their LCP image](https://almanac.httparchive.org/en/2025/performance).
- Fonts: [WOFF2 only, subset](https://web.dev/articles/font-best-practices), few weights, same origin. Preload one or two
  at most, with `crossorigin` even on [the same origin](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload),
  or it downloads twice. `font-display: swap` shows text early; `optional` also avoids the jump.
- `preconnect` only for one or two other origins that the first screen needs. An
  [unused one costs](https://web.dev/articles/efficiently-load-third-party-javascript).

## Caching and compression

Read the **real host's** config (`_headers`, `vercel.json`, `netlify.toml`, nginx, CDN). A local server proves nothing here.
If the user owns the live site: `curl -sI -H 'Accept-Encoding: br, gzip' <url>`.

| File | Header |
| --- | --- |
| Name has a content hash | [`Cache-Control: max-age=31536000, immutable`](https://web.dev/articles/http-cache) |
| HTML, and any name that stays the same | `no-cache`: keep it, but ask the server each time. Not a long `max-age`, or users get stuck on old files |
| Personal data | `private, no-cache`. `no-store` also [gives up the instant Back button](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching) in some browsers |

- Text files go out as Brotli or gzip. Images and WOFF2 are already packed.
- An `unload` listener can [stop instant Back](https://web.dev/articles/bfcache). Use `pagehide`.
- Is there a service worker? It answers before these headers do: `pwa-review`.

## Third-party scripts

List each one with its size, its main-thread time and who needs it. Then, in this order:
remove; load after the page is useful, or on the first tap (chat, video, maps: show a picture until then);
`async` or `defer`. Measure the page with and without it: that difference is its price, and the owner can decide.
Blocking one host in the copy is enough to test. Analytics and consent tools have legal and business owners: report, don't drop.

## Layout shift

The script names the biggest shift and what moved. What *moved* is rarely the cause: look for what appeared **above** it.

| Cause | Fix |
| --- | --- |
| Image, video, ad or embed with no size | `width`/`height`, `aspect-ratio` or `min-height` |
| Banner or message added at the top | Keep its space, or lay it over the page |
| Font swap | `size-adjust` and friends on the [fallback font](https://developer.chrome.com/blog/font-fallbacks); `next/font` does it for you |
| Moving with `top`, `left`, `height` | `transform` |
| Loading box smaller than the content | Same size as the real thing |

Movement within 500 ms of a tap [doesn't count](https://web.dev/articles/optimize-cls). Scrolling is not a tap.
