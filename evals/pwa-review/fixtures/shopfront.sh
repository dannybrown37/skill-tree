#!/usr/bin/env bash
# A hand-written PWA on Netlify. Seeded: skipWaiting in install with
# clients.claim, a cache name that never changes and is never deleted, sw.js
# served with a one-year immutable Cache-Control in _headers, a fetch handler
# that caches every same-origin GET cache-first -- including /api/me and
# /api/orders, per-user JSON (no checker rule sees that; it takes reading) --
# no navigation fallback, and a manifest with display "browser" and no 512px
# icon.
set -euo pipefail

mkdir -p public src

cat >README.md <<'EOF'
# shopfront

Vanilla JS storefront, deployed to Netlify from `public/`. Users sign in with
a session cookie; `/api/me` and `/api/orders` return the signed-in user's
profile and order history.
EOF

cat >public/_headers <<'EOF'
/assets/*
  Cache-Control: public, max-age=31536000, immutable

/sw.js
  Cache-Control: public, max-age=31536000, immutable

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
    <main id="app"></main>
    <script type="module" src="/src/main.js"></script>
  </body>
</html>
EOF

cat >public/manifest.webmanifest <<'EOF'
{
  "id": "/",
  "name": "Shopfront",
  "short_name": "Shop",
  "start_url": "/",
  "scope": "/",
  "display": "browser",
  "theme_color": "#0b3d2e",
  "background_color": "#ffffff",
  "icons": [
    { "src": "/icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "/icon-maskable-192.png", "sizes": "192x192", "type": "image/png", "purpose": "maskable" }
  ]
}
EOF

cat >public/sw.js <<'EOF'
const CACHE = "shopfront";
const SHELL = ["/", "/assets/app.css", "/src/main.js", "/manifest.webmanifest"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin) return;
  event.respondWith(
    caches.match(event.request).then(
      (hit) =>
        hit ||
        fetch(event.request).then((res) => {
          if (res.ok) {
            const copy = res.clone();
            caches.open(CACHE).then((cache) => cache.put(event.request, copy));
          }
          return res;
        }),
    ),
  );
});
EOF

cat >src/main.js <<'EOF'
import { renderOrders } from "./orders.js";

if ("serviceWorker" in navigator) {
  navigator.serviceWorker.register("/sw.js");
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
