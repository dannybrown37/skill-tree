# iOS and Safari

Where iOS/iPadOS Safari behaves differently from Chrome, from WebKit's own posts and Apple's
documentation. Report each difference that touches the app once, in the "iOS vs Chrome" line.

## Gaps vs Chrome

| Area | Chrome (Android/desktop) | iOS / iPadOS | Source |
| --- | --- | --- | --- |
| Install entry point | install prompt, `beforeinstallprompt` | Share menu → Add to Home Screen; Safari, Chrome, Edge, Firefox, Orion on 16.4+; no `beforeinstallprompt` | [MDN](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable#triggering_the_install_prompt) |
| Web Push | any tab, after permission | 16.4+, Home Screen web apps, manifest `display` standalone or fullscreen | [WebKit](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/) |
| Permission prompt | user gesture strongly advised | "in response to direct user interaction" required | same |
| Badging | `navigator.setAppBadge` | Home Screen web apps, 16.4+ | same |
| Manifest `id` | supported | supported from 16.4 | same |
| Icons | manifest icons | `apple-touch-icon` wins; manifest icons only if none (15.4+) | [WebKit 15.4](https://webkit.org/blog/12445/new-webkit-features-in-safari-15-4/#web-apps) |
| Storage cap in the browser | LRU under pressure | plus deletion after 7 days of Safari use without interaction | [WebKit](https://webkit.org/blog/10218/full-third-party-cookie-blocking-and-more/) |
| Storage quota | origin up to 60% of disk | Safari 17+: 60% (browser app), 15% (other apps); Home Screen app same as browser | [WebKit](https://webkit.org/blog/14403/updates-to-storage-policy/) |
| `persist()` | granted by engagement | granted by heuristics "like whether the website is opened as a Home Screen Web App" | same |
| SW partitioning | by origin | "further partitions service workers and service worker clients by the top level document origin" | [WebKit](https://webkit.org/blog/8090/workers-at-your-service/) |

## I1. Push that only works in the browser tab

- **Hazard:** an "Enable notifications" button shown in a Safari tab on iOS can never succeed:
  Web Push is for Home Screen web apps.
- **Spot:** `rg -n "PushManager|pushManager\.subscribe|Notification\.requestPermission"`, then
  check the UI gates on `'PushManager' in window` (absent in the iOS tab) or explains Add to
  Home Screen first.
- **Fix:** feature-detect, and on iOS-not-standalone show "Add to Home Screen to get alerts".
  Request permission from a tap.
- **Source:** [WebKit: Web Push for web apps on iOS and iPadOS](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/),
  [MDN PushManager.subscribe(): user gestures](https://developer.mozilla.org/en-US/docs/Web/API/PushManager/subscribe#responding_to_user_gestures).

## I2. Offline data promised in the Safari tab

- **Hazard:** the 7-day cap deletes IndexedDB, LocalStorage and "Service Worker registrations
  and cache" for a site the user hasn't interacted with in seven days of Safari use. The Home
  Screen app has its own counter and its own storage container — data saved in the tab does
  not carry into the installed app.
- **Spot:** `rg -in "offline" README.md docs/ src/ --glob '*.{md,tsx,jsx,html}'` for copy
  that promises offline use, then `rg -n "Add to Home Screen|display-mode|navigator\.standalone"`
  for a Home Screen step; data written before install that the installed app expects.
- **Fix:** sync to the server; on iOS make Home Screen install the offline path; call
  `persist()` from the installed app.
- **Source:** [WebKit: full third-party cookie blocking and more](https://webkit.org/blog/10218/full-third-party-cookie-blocking-and-more/),
  [web.dev: storage for the web, eviction](https://web.dev/articles/storage-for-the-web#eviction).

## I3. Legacy Apple meta tags

- **Hazard:** low. `apple-mobile-web-app-capable`, `apple-mobile-web-app-status-bar-style`
  ("no effect unless you first specify standalone mode") and `apple-touch-startup-image` come
  from Apple's 2016 archived guide; the manifest's `display` now drives standalone mode for
  Home Screen apps. They are harmless but not a substitute for a manifest.
- **Spot:** `rg -n "apple-mobile-web-app|apple-touch-startup-image" index.html`.
- **Fix:** keep the manifest authoritative; keep `apple-touch-icon` (M5); the rest is optional.
- **Source:** [Apple: configuring web applications (archived)](https://developer.apple.com/library/archive/documentation/AppleApplications/Reference/SafariWebContent/ConfiguringWebApplications/ConfiguringWebApplications.html),
  [WebKit: Web Push for web apps on iOS and iPadOS](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/).
