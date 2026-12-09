# Caching and offline

Which strategy each resource gets, and how offline navigation degrades. Each rule: the
hazard, how to spot it, the fix, the source.

## Strategy per resource type

From the offline cookbook. Read each `fetch` branch (or Workbox `registerRoute` /
`runtimeCaching` entry) and check it against this table:

| Resource | Strategy | Cookbook wording |
| --- | --- | --- |
| App shell, hashed JS/CSS, fonts (versioned with the build) | precache, cache first / cache only | "anything you'd consider static to a particular "version" of your site" |
| Most other same-origin GETs | cache, falling back to network | "this is how you'll handle the majority of requests" |
| Frequently updated, outside the build version (feeds, JSON that must be fresh) | network, falling back to cache | "a quick-fix for resources that update frequently" |
| Freshness non-essential (avatars) | stale-while-revalidate | "having the very latest version is non-essential" |
| Analytics, non-GET, anything with no offline equivalent | network only | "analytics pings, non-GET requests" |
| Failed navigations, secondary images | generic fallback | "an "Unavailable while offline" page" |

Sources: [cache only / cache falling back to network](https://web.dev/articles/offline-cookbook#cache-falling-back-to-network),
[network falling back to cache](https://web.dev/articles/offline-cookbook#network-falling-back-to-cache),
[stale-while-revalidate](https://web.dev/articles/offline-cookbook#stale-while-revalidate),
[network only](https://web.dev/articles/offline-cookbook#network-only),
[generic fallback](https://web.dev/articles/offline-cookbook#generic-fallback).

## C1. No navigation fallback

- **Hazard:** a fetch handler that only matches assets lets an offline navigation hit the
  network and fail with the browser's error page. The PWA checklist's core item: "During a
  service worker's install event, you can precache a custom offline page to show when a user
  goes offline."
- **Spot:** `rg -n "respondWith" sw.js` and `rg -n "mode\s*===?\s*['\"]navigate|NavigationRoute|navigateFallback|setCatchHandler" sw.js`.
  A `respondWith` with none of the second set = no navigation branch.
- **Fix:** branch on `request.mode === 'navigate'` ("A navigate request is created only while
  navigating between documents"). Multi-page site: network first, fall back to a precached
  `offline.html`. SPA: serve the cached shell (cache first or stale-while-revalidate),
  accepting that a new build shows on the next launch.
- **Source:** [web.dev: offline fallback page](https://web.dev/articles/offline-fallback-page),
  [web.dev PWA checklist: custom offline page](https://web.dev/articles/pwa-checklist#provides_a_custom_offline_page),
  [MDN Request.mode navigate](https://developer.mozilla.org/en-US/docs/Web/API/Request/mode#navigate).

## C2. Caching error responses

- **Hazard:** `cache.put()` stores whatever it is given. A 404/500 (or an opaque failure) put
  into a cache that is read cache-first is served forever: "caching an error response can
  result in a persistently broken experience if a cache-first or cache-only strategy is used."
  `Cache.add()` rejects non-2xx; `put()` does not check.
- **Spot:** `rg -n "\.put\(" -B6 sw.js` and look for `res.ok` / `status === 200` above each put.
- **Fix:** `if (response.ok) cache.put(...)`; Workbox: `CacheableResponsePlugin({ statuses: [200] })`.
- **Source:** [Chrome Workbox: opaque responses](https://developer.chrome.com/docs/workbox/caching-resources-during-runtime#opaque_responses),
  [MDN Cache.addAll() exceptions](https://developer.mozilla.org/en-US/docs/Web/API/Cache/addAll#exceptions).

## C3. Opaque responses

- **Hazard:** a `no-cors` cross-origin response is opaque: status 0, null body, empty headers
  ("A response to a cross-origin request whose mode was set to no-cors"). You can't tell
  success from failure, and Chrome pads each one: "even an opaque response of a few kilobytes
  will end up contributing around 7 megabytes towards your quota usage."
- **Spot:** `rg -n "no-cors|statuses:\s*\[\s*0|opaque"` in the SW and Workbox config;
  cross-origin `<img>`/`<script>` without `crossorigin` that the SW caches.
- **Fix:** request with CORS (`crossorigin` attribute, CDN `Access-Control-Allow-Origin`) so
  status is readable. If opaque is unavoidable: network first or stale-while-revalidate, never
  cache first, and an entry cap.
- **Source:** [MDN Response.type opaque](https://developer.mozilla.org/en-US/docs/Web/API/Response/type#opaque),
  [Chrome: understanding storage quota](https://developer.chrome.com/docs/workbox/understanding-storage-quota),
  [Chrome Workbox: opaque responses](https://developer.chrome.com/docs/workbox/caching-resources-during-runtime#opaque_responses).

## C4. Runtime caches that only grow

- **Hazard:** "You are also responsible for periodically purging cache entries." A runtime
  cache of hashed assets in a cache whose name never changes keeps every build's chunks; the
  cookbook warns "you'll need to be careful you don't bloat the storage of your origin."
- **Spot:** `rg -n "\.put\(|\.delete\(|ExpirationPlugin|maxEntries" sw.js`. Puts with no entry
  deletes and no expiration plugin.
- **Fix:** per-build cache names that activate deletes (L3), or an entry cap
  (`ExpirationPlugin({ maxEntries, maxAgeSeconds, purgeOnQuotaError: true })`). Runtime
  caches "should, in general, be resilient in the face of deletion".
- **Source:** [MDN Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache),
  [web.dev: cache persistence](https://web.dev/articles/offline-cookbook#cache-persistence),
  [Chrome: understanding storage quota](https://developer.chrome.com/docs/workbox/understanding-storage-quota).

## C5. Two cache layers disagree

- **Hazard:** the SW cache is checked first, then the HTTP cache: "The service worker requires
  additional cache-busting to override the HTTP cache". A network-first route can still get a
  stale HTTP-cached copy; a precache built from un-hashed URLs with a long `max-age` installs
  stale files into the new cache.
- **Spot:** compare the server's `Cache-Control` per path (`rg -n "max-age|immutable"`) with
  the SW's strategy for the same path. Un-hashed URLs (`/theme.js`, `/`) need `no-cache`.
- **Fix:** long `immutable` only for content-hashed URLs; `no-cache` for HTML, `sw.js`,
  manifest and un-hashed scripts; precache with `{ cache: 'reload' }` or revisioned URLs.
- **Source:** [web.dev: SW caching and HTTP caching](https://web.dev/articles/service-worker-caching-and-http-caching).
