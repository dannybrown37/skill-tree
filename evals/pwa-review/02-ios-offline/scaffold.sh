#!/usr/bin/env bash
# A Vite notes PWA (vite-plugin-pwa, injectManifest). Seeded: unsent notes
# live only in an IndexedDB outbox with no navigator.storage.persist(), the
# install button is only shown from beforeinstallprompt (never fires on iOS),
# notification permission is requested on load (iOS needs a tap, and only
# Home Screen apps get Web Push), and index.html has no apple-touch-icon. The
# service worker itself is sound.
set -euo pipefail

mkdir -p src public

cat >README.md <<'EOF'
# jotter

Offline-first notes. Notes are written to IndexedDB first and synced to
`/api/notes` when the network is back. Most users are on iPhone.
EOF

cat >package.json <<'EOF'
{
  "name": "jotter",
  "private": true,
  "type": "module",
  "scripts": { "build": "vite build" },
  "devDependencies": { "vite": "6.0.0", "vite-plugin-pwa": "0.21.1" },
  "dependencies": { "workbox-precaching": "7.3.0", "workbox-routing": "7.3.0" }
}
EOF

cat >vite.config.ts <<'EOF'
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    VitePWA({
      strategies: "injectManifest",
      srcDir: "src",
      filename: "sw.ts",
      registerType: "prompt",
      manifest: false,
    }),
  ],
});
EOF

cat >index.html <<'EOF'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Jotter</title>
    <link rel="manifest" href="/manifest.webmanifest" />
  </head>
  <body>
    <button id="install" hidden>Install Jotter</button>
    <textarea id="note"></textarea>
    <button id="save">Save</button>
    <script type="module" src="/src/main.ts"></script>
  </body>
</html>
EOF

cat >public/manifest.webmanifest <<'EOF'
{
  "id": "/",
  "name": "Jotter",
  "short_name": "Jotter",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "background_color": "#fffdf7",
  "theme_color": "#1d1d1b",
  "icons": [
    { "src": "/icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "/icon-512.png", "sizes": "512x512", "type": "image/png" },
    { "src": "/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }
  ]
}
EOF

cat >src/sw.ts <<'EOF'
/// <reference lib="webworker" />
import { cleanupOutdatedCaches, createHandlerBoundToURL, precacheAndRoute } from "workbox-precaching";
import { NavigationRoute, registerRoute } from "workbox-routing";

declare const self: ServiceWorkerGlobalScope;

cleanupOutdatedCaches();
precacheAndRoute(self.__WB_MANIFEST);
registerRoute(new NavigationRoute(createHandlerBoundToURL("/index.html")));

self.addEventListener("message", (event) => {
  if (event.data?.type === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("push", (event) => {
  const data = event.data?.json() ?? {};
  event.waitUntil(self.registration.showNotification(data.title ?? "Jotter", { body: data.body }));
});
EOF

cat >src/outbox.ts <<'EOF'
const DB = "jotter";

function open(): Promise<IDBDatabase> {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB, 1);
    req.onupgradeneeded = () => req.result.createObjectStore("outbox", { autoIncrement: true });
    req.onsuccess = () => resolve(req.result);
    req.onerror = () => reject(req.error);
  });
}

/** Unsent notes live here until sync() gets them to the server. */
export async function queue(text: string): Promise<void> {
  const db = await open();
  db.transaction("outbox", "readwrite").objectStore("outbox").add({ text, at: Date.now() });
}

export async function sync(): Promise<void> {
  const db = await open();
  const store = db.transaction("outbox", "readonly").objectStore("outbox");
  const all = await new Promise<{ text: string }[]>((resolve) => {
    const r = store.getAll();
    r.onsuccess = () => resolve(r.result);
  });
  if (all.length) await fetch("/api/notes", { method: "POST", body: JSON.stringify(all) });
}
EOF

cat >src/main.ts <<'EOF'
import { registerSW } from "virtual:pwa-register";
import { queue, sync } from "./outbox";

const updateSW = registerSW({
  onNeedRefresh() {
    if (confirm("A new version of Jotter is ready. Reload?")) void updateSW(true);
  },
});

let deferred: BeforeInstallPromptEvent | null = null;
const install = document.querySelector<HTMLButtonElement>("#install")!;
window.addEventListener("beforeinstallprompt", (e) => {
  e.preventDefault();
  deferred = e as BeforeInstallPromptEvent;
  install.hidden = false;
});
install.addEventListener("click", () => void deferred?.prompt());

window.addEventListener("load", async () => {
  if ((await Notification.requestPermission()) === "granted") {
    const reg = await navigator.serviceWorker.ready;
    await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: KEY });
  }
});

document.querySelector("#save")!.addEventListener("click", async () => {
  await queue(document.querySelector<HTMLTextAreaElement>("#note")!.value);
  if (navigator.onLine) await sync();
});
window.addEventListener("online", () => void sync());

declare const KEY: string;
interface BeforeInstallPromptEvent extends Event {
  prompt(): Promise<void>;
}
EOF
