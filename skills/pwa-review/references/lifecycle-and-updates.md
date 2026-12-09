# Lifecycle and updates

How a new service worker reaches users, and where that goes wrong. Each rule: the hazard,
how to spot it, the fix, the source.

Background, from the W3C spec and web.dev: a worker moves through installing → installed
(waiting) → activating → activated. A new version waits while any page still uses the old one,
so "only one version of your service worker is running at a time"
([web.dev](https://web.dev/articles/service-worker-lifecycle#waiting)). Update checks
happen on in-scope navigations and on events if there was no check "within the previous 24
hours"; a worker counts as updated if it is "byte-different"
([web.dev](https://web.dev/articles/service-worker-lifecycle#updates);
[W3C update algorithm](https://www.w3.org/TR/service-workers/#update-algorithm)).

## L1. skipWaiting / clients.claim take over pages loaded by the old version

- **Hazard:** "skipWaiting() means that your new service worker is likely controlling pages
  that were loaded with an older version." Old JS now talks to a new worker whose caches no
  longer hold its lazy chunks, or whose routes changed. `clients.claim()` adds pages that loaded
  without any worker; MDN: "this results in your service worker controlling pages that loaded
  regularly over the network."
- **Spot:** `rg -n "skipWaiting\(\)|clients\.claim\(\)|registerType:\s*['\"]autoUpdate|skipWaiting:\s*true|clientsClaim:\s*true"`.
  A `skipWaiting()` in the install handler (not a `message` handler) is the hazard. Then
  check what old pages need: `rg -n "import\(" src` (lazy chunks), and whether activate deletes
  the cache those chunks live in.
- **Fix:** let the new worker wait. Show "New version — reload" when
  `registration.waiting` appears, `postMessage` the waiting worker, call `self.skipWaiting()`
  in its `message` handler, and reload once on `navigator.serviceWorker`'s `controllerchange`.
  Keep auto-skip only where old pages can't break (no lazy chunks, no changed API contract),
  and say so in a comment.
- **Source:** [web.dev: skip the waiting phase](https://web.dev/articles/service-worker-lifecycle#skip_the_waiting_phase),
  [web.dev: clients.claim](https://web.dev/articles/service-worker-lifecycle#clientsclaim),
  [MDN Clients.claim()](https://developer.mozilla.org/en-US/docs/Web/API/Clients/claim),
  [W3C skipWaiting()](https://www.w3.org/TR/service-workers/#service-worker-global-scope-skipwaiting),
  [Chrome: handling service worker updates](https://developer.chrome.com/docs/workbox/handling-service-worker-updates)
  ("If they accept, messageSkipWaiting() tells the waiting service worker to invoke
  self.skipWaiting()").

## L2. Stale clients: no update path at all

- **Hazard:** with no prompt and no skip, a user who never closes the last tab (installed apps
  especially) keeps the old version indefinitely; "all open tabs that the current service
  worker is controlling must be closed or undergo a navigation".
- **Spot:** `rg -n "registration\.waiting|updatefound|controllerchange|onNeedRefresh|useRegisterSW"`.
  None of these, and no skipWaiting, means no update UX.
- **Fix:** the prompt flow in L1, or for apps that tolerate it, a reload on the next
  navigation. Chrome's guide: "There are no hard and fast rules for whether you should show a
  reload prompt" — pick one and state it.
- **Source:** [Chrome: handling service worker updates](https://developer.chrome.com/docs/workbox/handling-service-worker-updates).

## L3. Versioned caches and cleanup in activate

- **Hazard:** "Items in a Cache do not get updated unless explicitly requested; they don't
  expire unless deleted." A fixed cache name that never changes, or a new name with no
  cleanup, either serves stale files or keeps every old version in quota. The W3C spec: "The
  Cache objects do not expire unless authors delete the entries."
- **Spot:** `rg -n "caches\.open\(|caches\.delete\(|caches\.keys\(|cleanupOutdatedCaches"` in
  the SW. `caches.open` without `caches.delete` = no cleanup. A cache name constant
  (`const CACHE = "app-v2"`) that no build step bumps = stale shell.
- **Fix:** name caches by build (`app-${BUILD_ID}`), and in `activate` delete every key from
  `caches.keys()` not in the current set, inside `event.waitUntil`. Note web.dev's warning:
  "During activation, events such as fetch are put into a queue, thus a long activation could
  block page loads" — keep activate short. Workbox: `cleanupOutdatedCaches()`.
- **Source:** [MDN: deleting old caches](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers#deleting_old_caches),
  [MDN Cache](https://developer.mozilla.org/en-US/docs/Web/API/Cache),
  [W3C cache lifetimes](https://www.w3.org/TR/service-workers/#cache-lifetimes),
  [web.dev: on activate](https://web.dev/articles/offline-cookbook#on-activate).

## L4. sw.js itself served from the HTTP cache

- **Hazard:** if update checks are answered by the HTTP cache, users run the old worker until
  that entry expires. Since Chrome 68, update checks for the main script bypass the HTTP cache
  by default (`updateViaCache: 'imports'`), and since Chrome 78 imported scripts are
  byte-compared too — but the spec still lets the user agent obey `max-age` when
  `updateViaCache` is `'all'`, CDNs in front of the origin cache independently, and Chrome
  still advises "continue setting the Cache-Control: max-age=0 HTTP header on service worker
  scripts".
- **Spot:** `rg -n "updateViaCache"`; then find how `sw.js` is served:
  `rg -n "sw\.js|service-worker\.js" _headers netlify.toml vercel.json firebase.json *.conf`
  and server code (`rg -n "max-age|immutable|maxAge|express\.static|serveStatic" server/`). A
  static handler with `maxAge: '1y'` covers `sw.js` silently unless excluded.
- **Fix:** `Cache-Control: no-cache` (or `max-age=0`) on `sw.js` and anything it
  `importScripts`; leave `updateViaCache` at its default or `'none'`; long `immutable` only
  on content-hashed assets.
- **Source:** [Chrome: fresher service workers, by default](https://developer.chrome.com/blog/fresher-sw),
  [MDN register(): updateViaCache](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register#updateviacache),
  [W3C updateViaCache](https://www.w3.org/TR/service-workers/#service-worker-registration-updateviacache),
  [web.dev: SW caching and HTTP caching](https://web.dev/articles/service-worker-caching-and-http-caching).

## L5. Versioned service worker URL

- **Hazard:** registering `/sw.v2.js` or `/sw.js?v=123`: the cached page still registers the
  old URL, so the old worker serves the old page that names the old worker. web.dev: "This is
  usually bad practice for service workers, just update the script at its current location."
- **Spot:** `rg -n "register\([^)]*(sw|service-?worker)[^)]*(\?v=|\$\{|[.-][0-9a-f]{6,}\.js|-v[0-9]+\.js)"`.
- **Fix:** one stable URL; put the version inside the script.
- **Source:** [web.dev: avoid changing the URL of your service worker script](https://web.dev/articles/service-worker-lifecycle#avoid-url-change).

## L6. Scope

- **Hazard:** "A service worker can't have a scope broader than its own location";
  `register('/js/sw.js', { scope: '/' })` fails unless the server sends
  `Service-Worker-Allowed`. Default scope is "the directory where the service worker script is
  located", so a worker served from `/static/` never sees navigations to `/`.
- **Spot:** `rg -n "register\(" -A2 | rg "scope"`; `rg -in "service-worker-allowed"`.
- **Fix:** serve `sw.js` from the root, or send `Service-Worker-Allowed: /` on its response.
- **Source:** [MDN register(): Service-Worker-Allowed](https://developer.mozilla.org/en-US/docs/Web/API/ServiceWorkerContainer/register#using_service-worker-allowed_to_increase_service_worker_scope),
  [W3C path restriction](https://www.w3.org/TR/service-workers/#path-restriction).

## L7. Install: waitUntil and all-or-nothing precache

- **Hazard:** without `event.waitUntil`, install can complete before the precache is written.
  With it, `cache.addAll()` is all-or-nothing: "If any of the resources fail to be fetched, the
  cache.addAll() call rejects", and "If the promise is rejected, the installation fails" — one
  404 in a long precache list blocks every future update while the old worker stays.
- **Spot:** `rg -n "addEventListener\(['\"]install" -A12 sw.js | rg "waitUntil|addAll"`; size
  the list (`rg -c` on the precache array, or the Vite/Workbox manifest it reads).
- **Fix:** wrap in `waitUntil`; precache only what the shell needs (on install "as a
  dependency"); fetch bigger optional assets "not as a dependency" after install.
- **Source:** [MDN: install and activate](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers#install_and_activate_populating_your_cache),
  [MDN Cache.addAll() exceptions](https://developer.mozilla.org/en-US/docs/Web/API/Cache/addAll#exceptions),
  [web.dev: on install, as a dependency](https://web.dev/articles/offline-cookbook#on-install-as-dependency).

## L8. Secure context and MIME type

- **Hazard:** "Service workers must execute in secure contexts" (HTTPS, or localhost);
  the script must be served with a JavaScript MIME type or the update algorithm rejects it.
- **Spot:** `rg -n "http://" ` in deploy config for the app origin; check the server's MIME
  map for `.js` (`rg -n "\.js['\"]?\s*:" server/`).
- **Fix:** HTTPS everywhere the app is installed from; `text/javascript` for `sw.js`.
- **Source:** [W3C secure context](https://www.w3.org/TR/service-workers/#secure-context),
  [MDN: registering your worker](https://developer.mozilla.org/en-US/docs/Web/API/Service_Worker_API/Using_Service_Workers#registering_your_worker).

## L9. Navigation preload for network-first navigations

- **Hazard:** "A service worker cannot process events from the browser until it has booted";
  a network-first navigation handler adds SW boot time to every page load.
- **Spot:** `rg -n "mode\s*===?\s*['\"]navigate" -A4 sw.js | rg "fetch\("` finds a
  network-first navigate branch; `rg -n "navigationPreload|preloadResponse" sw.js` empty means
  no preload.
- **Fix:** enable it in `activate` and use `await event.preloadResponse` before `fetch`.
- **Source:** [MDN NavigationPreloadManager](https://developer.mozilla.org/en-US/docs/Web/API/NavigationPreloadManager),
  [W3C enable()](https://www.w3.org/TR/service-workers/#navigation-preload-manager-enable).
