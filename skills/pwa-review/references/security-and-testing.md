# Security, privacy and testing

Private data in the service worker's caches, push hygiene, and how to prove a finding. Each
rule: the hazard, how to spot it, the fix, the source.

## P1. Private API responses in Cache Storage

- **Hazard:** "The caching API doesn't honor HTTP caching headers" — a response marked
  `Cache-Control: private, no-store` is stored anyway if the SW puts it, and "The Cache objects
  do not expire unless authors delete the entries." Per-user JSON cached by a runtime route
  survives logout and is readable by anyone who next uses the profile, or served to the next
  account on a shared device.
- **Spot:** `rg -n "registerRoute|urlPattern|runtimeCaching" -A4 | rg -i "api|graphql|me\b|user|account"`;
  in hand-written SWs, check the fetch handler returns early for `/api/` *before* any branch
  that puts. Also `rg -n "credentials:\s*['\"]include|Authorization" sw.js`.
- **Fix:** `NetworkOnly` (or no route) for authenticated APIs. If offline reads are needed,
  keep that data in IndexedDB owned by the app, keyed by user, and wiped on logout.
- **Source:** [MDN Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache),
  [W3C cache lifetimes](https://www.w3.org/TR/service-workers/#cache-lifetimes),
  [web.dev: network only](https://web.dev/articles/offline-cookbook#network-only).

## P1b. Cookie-authenticated requests look anonymous in the SW

- **Hazard:** a session-cookie app has no `Authorization` header to grep for, but its
  requests are still per-user: `credentials` defaults to `same-origin` ("Only send and include
  credentials for same-origin requests. This is the default."), so `fetch(event.request)` in
  the SW sends the session cookie and gets that user's response. A cache-first branch for
  "all same-origin GETs" caches it. The worker can't check the session itself: service
  workers "have no DOM access", so no `document.cookie`.
- **Spot:** in a hand-written fetch handler, find the branch every same-origin GET reaches
  (`rg -n "origin\s*[!=]==?\s*(self\.)?location\.origin" -A12 sw.js`) and check whether an
  `/api`/HTML-with-user-data path returns before any `put`. The checker's `CACHE-API-ROUTE`
  only sees Workbox routes, so this one is reading.
- **Fix:** an explicit allowlist of cacheable paths (`/assets/`, `/fonts/`, the shell) instead
  of "everything same-origin"; `/api/` returns early with no `respondWith`.
- **Source:** [MDN Request.credentials](https://developer.mozilla.org/en-US/docs/Web/API/Request/credentials#same-origin),
  [MDN Service Worker API](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API#service_worker_concepts_and_usage).

## P2. Logout and unpair leave data behind

- **Hazard:** logout that clears cookies but not Cache Storage, IndexedDB or the SW
  registration leaves the previous user's data on the device. `Clear-Site-Data: "storage"`
  covers localStorage, sessionStorage, IndexedDB and "Service worker registrations" (it calls
  `unregister`); MDN's list does not name Cache Storage, and `"cache"` is described as the
  browser's HTTP cache.
- **Spot:** find the logout/unpair handler (`rg -n "logout|signOut|unpair|revoke"`) and list
  what it clears: `caches.delete`, `indexedDB.deleteDatabase`, `localStorage`, OPFS
  `removeEntry`, `registration.unregister`, `Clear-Site-Data`.
- **Fix:** on logout, delete every user-data cache by name (`caches.keys()` → `caches.delete`)
  and every user database, and send `Clear-Site-Data: "storage"` from the logout response.
  Keep the app shell cache if it holds nothing personal.
- **Source:** [MDN Clear-Site-Data: storage](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Clear-Site-Data#storage).

## P3. Push subscription hygiene

- **Hazard:** a push subscription endpoint "needs to be kept secret"; MDN warns "it is vitally
  important that you protect against CSRF/XSRF issues in your app" on the subscribe endpoint.
  Chrome and Edge "will reject the Promise if userVisibleOnly is not set to true". Asking for
  permission on load gets denied and, on iOS, is not allowed outside direct user interaction.
- **Spot:** `rg -n "pushManager\.subscribe|requestPermission|/push/subscribe"`; check the server
  route is authenticated and CSRF-protected, and that `push` handlers always show a
  notification.
- **Fix:** `{ userVisibleOnly: true, applicationServerKey }`, prompt from a click after an
  in-context explanation, authenticate and CSRF-protect the subscribe route, don't log
  endpoints.
- **Source:** [MDN Push API](https://developer.mozilla.org/en-US/docs/Web/API/Push_API),
  [MDN PushManager.subscribe(): userVisibleOnly](https://developer.mozilla.org/en-US/docs/Web/API/PushManager/subscribe#uservisibleonly),
  [WebKit: Web Push for web apps on iOS and iPadOS](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/).

## Testing: prove the finding

### Playwright

- Offline: `await context.setOffline(true)` after the SW controls the page
  (`await page.evaluate(() => navigator.serviceWorker.ready)` and poll
  `navigator.serviceWorker.controller`), then `page.reload()` and assert the shell or offline
  page renders. [setOffline](https://playwright.dev/docs/api/class-browsercontext#browser-context-set-offline)
- "Service workers are only supported on Chromium-based browsers" in Playwright; an
  iOS/WebKit project can't exercise the SW.
  [Playwright: service workers](https://playwright.dev/docs/service-workers#how-to-disable-service-workers)
- Routing: "browserContext.route() will not intercept requests intercepted by Service Worker";
  set `serviceWorkers: 'block'` in tests that mock the network, and don't expect to route
  updated `sw.js` fetches ("Requests for updated Service Worker main script code currently
  cannot be routed").
  [route](https://playwright.dev/docs/api/class-browsercontext#browser-context-route),
  [known limitations](https://playwright.dev/docs/service-workers#known-limitations)
- Update flow: deploy build A, load, deploy build B, reload; assert a waiting worker and the
  update prompt (L1), and that no request 404s.

### Chrome DevTools (Application panel)

- Manifest: shows an "Installability" section when install is blocked.
- Service workers: "Update on reload" forces an update on every load (turn it **off** to
  reproduce real update bugs); "Offline"; "Bypass for network".
- Cache Storage: "a read-only list of resources" per cache — check for API responses and
  old-version caches.
- Sources: [DevTools: progressive web apps](https://developer.chrome.com/docs/devtools/progressive-web-apps),
  [DevTools: view cache data](https://developer.chrome.com/docs/devtools/storage/cache).

Lighthouse is no longer an option for this: Chrome "decided to remove this category from
Lighthouse" ([Chrome](https://developer.chrome.com/blog/update-install-criteria)).
