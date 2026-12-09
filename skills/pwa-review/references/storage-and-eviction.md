# Storage and eviction

How much an origin can keep, when the browser deletes it, and what the app must do about it.
Each rule: the hazard, how to spot it, the fix, the source.

## Quotas (as documented)

| Browser | Per-origin quota | Source |
| --- | --- | --- |
| Chrome / Chromium | up to 60% of total disk, best-effort or persistent | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria) |
| Firefox | best-effort: smaller of 10% of disk or 10 GiB group limit; persistent: up to 50% of disk | [MDN](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria) |
| Safari 17+ (browser app) | origin up to 60% of disk, overall up to 80% | [WebKit: updates to storage policy](https://webkit.org/blog/14403/updates-to-storage-policy/) |
| Safari 17+ (other WebKit apps) | origin up to 15%, overall up to 20% | same |
| Safari Home Screen web app | "the same origin quota and overall quota as when it is opened in a browser app" | same |

Quota is not a promise: WebKit says it "might change based on factors like existing usage and
site visit frequency", and MDN's `estimate()` values "are not exact".

## S1. Best-effort storage gets evicted, whole origin at once

- **Hazard:** by default storage is best-effort. Under pressure "Browsers use a Least Recently
  Used (LRU) policy", and when an origin is evicted "all of its data, not parts of it, is
  deleted at the same time" — Cache Storage, IndexedDB, the lot. WebKit's 2018 note still
  applies: "Web Applications must be resilient to any individual cache, cache entry or service
  worker being removed."
- **Spot:** what lives only on the device? `rg -n "indexedDB\.open|openDB\(|new Dexie|localforage|getDirectory\(\)|localStorage\.setItem"`;
  look for an outbox / unsent queue / drafts.
- **Fix:** treat device storage as a cache of server state. Anything the user can't lose
  (unsent edits) syncs as soon as it can, and the UI says when it hasn't.
- **Source:** [MDN: storage pressure eviction](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria#storage_pressure_eviction),
  [WebKit: workers at your service](https://webkit.org/blog/8090/workers-at-your-service/).

## S2. No persist() request

- **Hazard:** without `navigator.storage.persist()` the origin stays best-effort. Persistent
  data "is only evicted, or deleted, if the user chooses to." The grant is not guaranteed:
  "The browser may or may not honor the request"; Safari and most Chromium browsers decide by
  interaction history, and WebKit "grants a request based on heuristics like whether the
  website is opened as a Home Screen Web App."
- **Spot:** `rg -n "storage\.persist\(|storage\.persisted\(|storage\.estimate\("`. Offline data
  (S1) with none of these is the finding.
- **Fix:** call `persist()` once the user depends on offline data (after pairing, after the
  first offline save), log/inspect the boolean, and don't assume `true`. Firefox shows a
  prompt, so ask in context.
- **Source:** [MDN StorageManager.persist()](https://developer.mozilla.org/en-US/docs/Web/API/StorageManager/persist),
  [MDN: does browser-stored data persist?](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria#does_browser-stored_data_persist),
  [WebKit: updates to storage policy](https://webkit.org/blog/14403/updates-to-storage-policy/).

## S3. Safari's 7-day cap on script-writable storage

- **Hazard:** with tracking prevention on, Safari deletes "all of a website's script-writable
  storage after seven days of Safari use without user interaction on the site" — IndexedDB,
  LocalStorage, SessionStorage, and "Service Worker registrations and cache". Home Screen web
  apps "are not part of Safari and thus have their own counter of days of use", and web.dev
  states the policy "does not apply to installed PWAs that have been added to the home
  screen." Note the Home Screen app also gets a separate storage container from Safari.
- **Spot:** `rg -n "display-mode|navigator\.standalone" src/` empty while
  `rg -n "indexedDB\.open|localStorage\.setItem|caches\.open" src/ public/` isn't: the app
  keeps data without knowing whether it runs in a Safari tab or the Home Screen app.
- **Fix:** tell iOS users to Add to Home Screen for offline use; re-fetch on launch; never
  keep the only copy of user data in Safari-tab storage.
- **Source:** [WebKit: full third-party cookie blocking and more](https://webkit.org/blog/10218/full-third-party-cookie-blocking-and-more/),
  [MDN: proactive eviction](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria#proactive_eviction),
  [web.dev: storage for the web, eviction](https://web.dev/articles/storage-for-the-web#eviction).

## S4. QuotaExceededError not handled

- **Hazard:** "Both IndexedDB and the Cache API throw a DOMError named QuotaExceededError when
  you've exceeded the quota available." A swallowed rejection in the SW (`.catch(() => {})`
  around `put`) silently stops caching; an unhandled one in install fails the update.
- **Spot:** `rg -n "QuotaExceededError|\.catch\(\(\) => (\{\}|undefined|null)\)" sw.js src/`.
- **Fix:** catch `QuotaExceededError` by name, evict your own oldest data, and surface it;
  check headroom with `navigator.storage.estimate()` before large writes.
- **Source:** [web.dev: storage for the web, over quota](https://web.dev/articles/storage-for-the-web#over-quota),
  [MDN: when an origin fills its quota](https://developer.mozilla.org/en-US/docs/Web/API/Storage_API/Storage_quotas_and_eviction_criteria#what_happens_when_an_origin_fills_its_quota),
  [MDN StorageManager.estimate()](https://developer.mozilla.org/en-US/docs/Web/API/StorageManager/estimate).
