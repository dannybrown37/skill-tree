# Manifest and install

What the manifest must say for the app to install, keep its identity, and look right. Each
rule: the hazard, how to spot it, the fix, the source.

The W3C manifest spec defines members but not installability criteria; those are per
browser. Chrome's are below. Firefox "does not support installing PWAs using a manifest file";
iOS 16.4+ installs from the Share menu in Safari, Chrome, Edge, Firefox and Orion
([MDN](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable#browser_support)).

## M1. Chrome install criteria

- **Hazard:** a missing field means no install prompt and no menu install in Chrome. Required:
  `short_name` or `name`; `icons` that "must include a 192px and a 512px icon"; `start_url`;
  `display` "must be one of fullscreen, standalone, minimal-ui, or window-controls-overlay";
  `prefer_related_applications` "must not be present, or be false"; served over HTTPS; plus
  engagement (a click/tap and 30 seconds on the page).
- **Fetch handler:** Chrome "removed the requirement to have a service worker that implements
  the fetch() method for installation from the menu" (108 mobile, 112 desktop), but "the
  algorithm that displays the install prompt still requires the presence of a fetch()
  handler". An app relying on `beforeinstallprompt` still needs one.
- **Spot:** the checker's `MANIFEST-*` rules; `rg -n "rel=.manifest" index.html` to confirm the
  page links it; check the server's MIME for `.webmanifest` (`application/manifest+json`).
- **Fix:** add the missing members. DevTools → Application → Manifest shows an
  "Installability" section when something blocks install.
- **Source:** [web.dev: install criteria](https://web.dev/articles/install-criteria),
  [Chrome: update to install criteria](https://developer.chrome.com/blog/update-install-criteria),
  [W3C: linking a manifest](https://www.w3.org/TR/appmanifest/#using-a-link-element-to-link-to-a-manifest).

## M2. id, start_url and scope

- **Hazard:** without `id` the identity is the start URL (id processing starts
  from start_url), so changing `start_url` later ("/" → "/app") makes browsers treat it as "a
  distinct application". If `start_url` is not within `scope`, the declared scope is dropped
  and the default (start URL's directory) applies; links outside scope open in the browser.
- **Spot:** `rg -n '"(id|start_url|scope)"' *.webmanifest public/`.
- **Fix:** pin `"id": "/"` (or the current start URL) before users install; set
  `"scope": "/"` (the spec says authors "should always include a scope member preferably set
  to "/"") and keep `start_url` inside it.
- **Source:** [W3C id member](https://www.w3.org/TR/appmanifest/#id-member),
  [W3C scope member](https://www.w3.org/TR/appmanifest/#scope-member),
  [W3C start_url member](https://www.w3.org/TR/appmanifest/#start_url-member).

## M3. display and display_override

- **Hazard:** `display` defaults to `browser`, which installs nothing in Chrome; a requested
  mode the browser lacks falls back along fullscreen → standalone → minimal-ui → browser. CSS
  that assumes standalone (no back button) breaks in the fallback.
- **Spot:** `rg -n '"display' *.webmanifest`; `rg -n "display-mode" src/` for CSS/JS that adapts.
- **Fix:** `"display": "standalone"` (iOS Web Push requires standalone or fullscreen). Use
  `@media (display-mode: standalone)` to adapt; MDN notes the matched mode "may not be the same
  as the value requested in the manifest".
- **Source:** [W3C display member](https://www.w3.org/TR/appmanifest/#display-member),
  [MDN display-mode](https://developer.mozilla.org/en-US/docs/Web/CSS/@media/display-mode).

## M4. Icons: sizes, maskable and the safe zone

- **Hazard:** without a maskable icon, Android masks an `any` icon onto a white shape. A
  maskable icon whose art crosses the safe zone gets cropped: the safe zone is a centred circle
  "with a radius of 2/5 (40%) of the icon size". `"purpose": "any maskable"` on one file shows
  padded art where a plain icon was expected — web.dev: "We don't recommend using multiple
  purposes for maskable icons."
- **Spot:** `rg -n '"purpose"|"sizes"' *.webmanifest`; open the maskable PNG and check the art
  sits inside the inner 80% diameter.
- **Fix:** separate files — 192 and 512 `any`, plus a 512 `maskable` with padding.
- **Source:** [W3C icon masks](https://www.w3.org/TR/appmanifest/#icon-masks),
  [W3C purpose member](https://www.w3.org/TR/appmanifest/#purpose-member),
  [web.dev: maskable icons, adopting](https://web.dev/articles/maskable-icon#how),
  [web.dev: are my icons ready](https://web.dev/articles/maskable-icon#ready).

## M5. apple-touch-icon

- **Hazard:** on iOS, "apple-touch-icon will take precedence over the Manifest-declared icons";
  Safari only uses manifest icons (since 15.4) "when there is no apple-touch-icon defined", and
  only those that omit `purpose` or say `any`. A maskable-only manifest gives iOS no icon it
  will use.
- **Spot:** `rg -n "apple-touch-icon" index.html public/`.
- **Fix:** `<link rel="apple-touch-icon" href="/apple-touch-icon.png">` with an opaque 180x180
  PNG.
- **Source:** [WebKit: Safari 15.4 web apps](https://webkit.org/blog/12445/new-webkit-features-in-safari-15-4/#web-apps),
  [WebKit: Web Push for web apps on iOS and iPadOS](https://webkit.org/blog/13878/web-push-for-web-apps-on-ios-and-ipados/).

## M6. Install UI built only on beforeinstallprompt

- **Hazard:** MDN's event page marks `beforeinstallprompt` "Limited availability" and says
  "There's no guaranteed time this event is fired"; MDN's installability guide says it "is not
  supported on iOS", and Firefox doesn't install manifest PWAs at all. An install button that only appears from
  that event never shows on iOS, Safari or Firefox.
- **Spot:** `rg -n "beforeinstallprompt|display-mode|navigator\.standalone"`.
- **Fix:** keep the deferred-prompt button for Chromium (`preventDefault()`, `prompt()` from a
  click). Elsewhere, detect installed state with `(display-mode: standalone)` and show
  platform instructions (iOS: Share → Add to Home Screen).
- **Source:** [MDN beforeinstallprompt](https://developer.mozilla.org/en-US/docs/Web/API/Window/beforeinstallprompt_event),
  [MDN: triggering the install prompt](https://developer.mozilla.org/en-US/docs/Web/Progressive_web_apps/Guides/Making_PWAs_installable#triggering_the_install_prompt).
