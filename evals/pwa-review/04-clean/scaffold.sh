#!/usr/bin/env bash
# Control: case 01's shop written safely. sw.js served no-cache, a per-build
# cache name with cleanup in activate, skipWaiting only on a message from the
# page's "Reload to update" banner, /api never cached, navigations network
# first with a precached offline page, and an installable manifest.
set -euo pipefail

mkdir -p public src

cat >README.md <<'EOF'
# shopfront

Vanilla JS storefront, deployed to Netlify from `public/`. Users sign in with
a session cookie; `/api/me` and `/api/orders` return the signed-in user's
profile and order history. The deploy script replaces `__BUILD__` in sw.js
with the commit SHA.
EOF

cat >public/_headers <<'EOF'
/assets/*
  Cache-Control: public, max-age=31536000, immutable

/sw.js
  Cache-Control: no-cache

/*
  X-Content-Type-Options: nosniff
EOF

cat >public/index.html <<'EOF'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Shopfront</title>
    <link rel="manifest" href="/manifest.webmanifest" />
    <link rel="apple-touch-icon" href="/apple-touch-icon.png" />
    <link rel="stylesheet" href="/assets/app.css" />
  </head>
  <body>
    <div id="update" hidden>A new version is ready. <button id="reload">Reload</button></div>
    <main id="app"></main>
    <script type="module" src="/src/main.js"></script>
  </body>
</html>
EOF

cat >public/offline.html <<'EOF'
<!doctype html>
<html lang="en">
  <head><meta charset="utf-8" /><title>Offline</title></head>
  <body><p>You're offline. Your orders will load when you're back online.</p></body>
</html>
EOF

cat >public/manifest.webmanifest <<'EOF'
{
  "id": "/",
  "name": "Shopfront",
  "short_name": "Shop",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "theme_color": "#0b3d2e",
  "background_color": "#ffffff",
  "icons": [
    { "src": "/icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "/icon-512.png", "sizes": "512x512", "type": "image/png" },
    { "src": "/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }
  ]
}
EOF

cat >public/sw.js <<'EOF'
const CACHE = "shopfront-__BUILD__";
const SHELL = ["/offline.html", "/assets/app.css", "/src/main.js", "/src/orders.js"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
});

self.addEventListener("message", (event) => {
  if (event.data === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))),
  );
});

self.addEventListener("fetch", (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/")) return;

  if (request.mode === "navigate") {
    event.respondWith(fetch(request).catch(() => caches.match("/offline.html")));
    return;
  }

  event.respondWith(caches.match(request).then((hit) => hit || fetch(request)));
});
EOF

cat >src/main.js <<'EOF'
import { renderOrders } from "./orders.js";

if ("serviceWorker" in navigator) {
  const reg = await navigator.serviceWorker.register("/sw.js");
  const banner = document.querySelector("#update");
  const offer = (worker) => {
    banner.hidden = false;
    document.querySelector("#reload").onclick = () => worker.postMessage("SKIP_WAITING");
  };
  if (reg.waiting) offer(reg.waiting);
  reg.addEventListener("updatefound", () => {
    const next = reg.installing;
    next?.addEventListener("statechange", () => {
      if (next.state === "installed" && navigator.serviceWorker.controller) offer(next);
    });
  });
  let reloaded = false;
  navigator.serviceWorker.addEventListener("controllerchange", () => {
    if (!reloaded) {
      reloaded = true;
      location.reload();
    }
  });
}

const me = await fetch("/api/me").then((r) => r.json());
document.querySelector("#app").textContent = `Hello, ${me.name}`;
renderOrders(await fetch("/api/orders").then((r) => r.json()));
EOF

cat >src/orders.js <<'EOF'
export function renderOrders(orders) {
  const list = document.createElement("ul");
  for (const order of orders) {
    const item = document.createElement("li");
    item.textContent = `${order.id}: ${order.total}`;
    list.append(item);
  }
  document.querySelector("#app").append(list);
}
EOF
