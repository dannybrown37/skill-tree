# Sources

Read on 2027-01-01. Linked where each rule is used.

| Source | Used for | Know this |
| --- | --- | --- |
| web.dev: [Web Vitals](https://web.dev/articles/vitals), [LCP](https://web.dev/articles/optimize-lcp), [INP](https://web.dev/articles/inp), [optimize INP](https://web.dev/articles/optimize-inp), [CLS](https://web.dev/articles/optimize-cls), [long tasks](https://web.dev/articles/optimize-long-tasks) | Limits, parts, fixes | The limits are for the 75th percentile of real visits |
| web.dev: [lab and field](https://web.dev/articles/lab-and-field-data-differences) | What a lab run can't show | |
| web.dev: [forced layout](https://web.dev/articles/avoid-large-complex-layouts-and-layout-thrashing), [page size](https://web.dev/articles/dom-size-and-interactivity), [content-visibility](https://web.dev/articles/content-visibility), [virtual lists](https://web.dev/articles/virtualize-long-lists-react-window) | Freezes | |
| web.dev: [fetch priority](https://web.dev/articles/fetch-priority), [fonts](https://web.dev/articles/font-best-practices), [lazy images](https://web.dev/articles/browser-level-image-lazy-loading), [responsive images](https://web.dev/learn/performance/image-performance), [third parties](https://web.dev/articles/efficiently-load-third-party-javascript), [HTTP cache](https://web.dev/articles/http-cache), [first byte](https://web.dev/articles/optimize-ttfb), [bfcache](https://web.dev/articles/bfcache) | Loading | |
| Lighthouse: [scoring](https://developer.chrome.com/docs/lighthouse/performance/performance-scoring), [variability](https://github.com/GoogleChrome/lighthouse/blob/main/docs/variability.md), [throttling](https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md) | Noise, phone settings | The scoring page is from 2019 with later weights added |
| Chrome: [Performance panel](https://developer.chrome.com/docs/devtools/performance/reference), [render-blocking](https://developer.chrome.com/docs/performance/insights/render-blocking), [coverage](https://developer.chrome.com/docs/devtools/coverage), [memory](https://developer.chrome.com/docs/devtools/memory-problems), [font fallbacks](https://developer.chrome.com/blog/font-fallbacks), [CrUX](https://developer.chrome.com/docs/crux/methodology) | Traces, causes | CrUX leaves out Chrome on iOS |
| MDN: [content-visibility](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/Properties/content-visibility), [preload](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preload), [preconnect](https://developer.mozilla.org/en-US/docs/Web/HTML/Reference/Attributes/rel/preconnect), [HTTP caching](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Caching), [compression](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Compression) | Browser behaviour | |
| React: [memo](https://react.dev/reference/react/memo), [useMemo](https://react.dev/reference/react/useMemo), [lazy](https://react.dev/reference/react/lazy), [Profiler](https://react.dev/reference/react/Profiler), [useDeferredValue](https://react.dev/reference/react/useDeferredValue), [Effects](https://react.dev/learn/you-might-not-need-an-effect), [React Compiler](https://react.dev/learn/react-compiler/introduction) | Repeated renders, splitting | `<Profiler>` is off in a normal production build |
| [Web Almanac 2025, Performance](https://almanac.httparchive.org/en/2025/performance) | How common a fault is | Describes the web, not this page |
| [web-vitals](https://github.com/GoogleChrome/web-vitals) | How LCP's parts are worked out; real-user numbers | |

## Where they disagree

| Question | They say | We follow |
| --- | --- | --- |
| Which slowdown? | Lighthouse works a slow load out from a fast one by default, for speed and steadiness. Its docs want live throttling for a deep look | **Live**: the trace and the numbers must come from the same kind of run |
| Is `content-visibility` ready? | MDN: in all main browsers since September 2024. web.dev: since September 2025 | **Use it as an extra.** Where it's missing, the page only draws as before |
| `memo` everywhere? | React: no great harm, but harder to read, and often broken by one new prop | **Only where a trace shows the time** |
| Is a big page a fault? | Lighthouse: over 1,400 elements. web.dev: cost grows, but not in a straight line | **A lead**, until the trace shows style or layout |
| Inline the first screen's CSS? | The LCP guide lists it. Chrome's render-blocking page says most sites don't need it | **Last resort** |
| When is a change real? | Lighthouse: use medians, no rule given | **Ranges that don't overlap, 5 or more runs** *(ours)* |
