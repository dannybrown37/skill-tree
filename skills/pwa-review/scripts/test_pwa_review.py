"""Rule tests for the pwa-review checker."""

from __future__ import annotations

import json
from typing import TYPE_CHECKING

import pytest

from pwa_review_cli import (
    AREAS,
    EXIT_FINDINGS,
    EXIT_OK,
    EXIT_UNUSABLE,
    RULES,
    main,
    scan_paths,
    scan_text,
)

if TYPE_CHECKING:
    from pathlib import Path


def rules_hit(filename: str, text: str) -> set[str]:
    return {finding.rule for finding in scan_text(filename, text)}


def lines_hit(filename: str, text: str, rule: str) -> list[int]:
    return [f.line for f in scan_text(filename, text) if f.rule == rule]


GOOD_SW = """\
const VERSION = "app-v7";
const PRECACHE = ["/", "/offline.html", "/app.css"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(VERSION).then((c) => c.addAll(PRECACHE)));
});

self.addEventListener("message", (event) => {
  if (event.data === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(
        keys.filter((k) => k !== VERSION).map((k) => caches.delete(k)),
      ),
    ),
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.mode === "navigate") {
    event.respondWith(
      fetch(event.request).catch(() => caches.match("/offline.html")),
    );
    return;
  }
  event.respondWith(
    caches.match(event.request).then(async (hit) => {
      if (hit) return hit;
      const res = await fetch(event.request);
      if (res.ok) {
        const cache = await caches.open(VERSION);
        await cache.put(event.request, res.clone());
        trim(cache);
      }
      return res;
    }),
  );
});

async function trim(cache) {
  const keys = await cache.keys();
  if (keys.length > 60) await cache.delete(keys[0]);
}
"""


def test_good_service_worker_is_clean() -> None:
    assert scan_text('sw.js', GOOD_SW) == []


def test_every_rule_names_a_known_area_and_https_ref() -> None:
    for rule in RULES.values():
        assert rule.area in AREAS
        assert rule.ref.startswith('https://')
        assert rule.severity in {'high', 'medium', 'low'}


# -- lifecycle --------------------------------------------------------------

SW_SKIP_IN_INSTALL = """\
self.addEventListener("install", (event) => {
  event.waitUntil(caches.open("v1").then((c) => c.addAll(["/"])));
  self.skipWaiting();
});
self.addEventListener("activate", (e) => e.waitUntil(clients.claim()));
self.addEventListener("fetch", (e) => {
  if (e.request.mode === "navigate") e.respondWith(fetch(e.request));
});
"""


def test_skip_waiting_without_message_gate_is_flagged() -> None:
    assert lines_hit('sw.js', SW_SKIP_IN_INSTALL, 'SKIPWAITING-UNGATED') == [3]


def test_message_listener_elsewhere_does_not_gate_install_skip() -> None:
    text = (
        'self.addEventListener("install", () => self.skipWaiting());\n'
        'self.addEventListener("message", (e) => {\n'
        '  if (e.data === "claim") e.waitUntil(self.clients.claim());\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'SKIPWAITING-UNGATED') == [1]


@pytest.mark.parametrize(
    ('filename', 'text'),
    [
        ('vite.config.ts', "VitePWA({ registerType: 'autoUpdate' })\n"),
        ('next.config.js', 'withPWA({ skipWaiting: true })\n'),
        ('workbox-config.js', 'module.exports = { skipWaiting: true };\n'),
    ],
)
def test_build_tool_auto_skip_waiting_is_flagged(
    filename: str,
    text: str,
) -> None:
    assert 'SKIPWAITING-UNGATED' in rules_hit(filename, text)


def test_install_without_wait_until_is_flagged() -> None:
    text = (
        'self.addEventListener("install", () => {\n'
        '  caches.open("v1").then((c) => c.addAll(["/"]));\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'INSTALL-NO-WAITUNTIL') == [1]


@pytest.mark.parametrize(
    'call',
    [
        'navigator.serviceWorker.register("/sw.js?v=" + BUILD)',
        'navigator.serviceWorker.register(`/sw.js?v=${hash}`)',
        "navigator.serviceWorker.register('/sw-3f9a1c2b.js')",
        "navigator.serviceWorker.register('/service-worker-v2.js')",
    ],
)
def test_versioned_service_worker_url_is_flagged(call: str) -> None:
    assert 'SW-URL-VERSIONED' in rules_hit('main.ts', call + '\n')


@pytest.mark.parametrize(
    'call',
    [
        "navigator.serviceWorker.register('/sw.js')",
        "navigator.serviceWorker.register('/sw.js', { scope: '/' })",
        "navigator.serviceWorker.register(new URL('demo-sw.js', base))",
    ],
)
def test_stable_service_worker_url_is_clean(call: str) -> None:
    assert 'SW-URL-VERSIONED' not in rules_hit('main.ts', call + '\n')


def test_update_via_cache_all_is_flagged() -> None:
    text = (
        "navigator.serviceWorker.register('/sw.js', "
        "{ updateViaCache: 'all' });\n"
    )
    assert 'UPDATEVIACACHE-ALL' in rules_hit('main.ts', text)


@pytest.mark.parametrize(
    ('call', 'hit'),
    [
        ("register('/js/sw.js', { scope: '/' })", True),
        ("register('/static/app/sw.js', { scope: '/static/' })", True),
        ("register('/js/sw.js', { scope: '/js/app/' })", False),
        ("register('/sw.js', { scope: '/' })", False),
        ("register('/js/sw.js')", False),
    ],
)
def test_scope_broader_than_script_directory(call: str, *, hit: bool) -> None:
    text = f'navigator.serviceWorker.{call};\n'
    assert ('SW-SCOPE-BROADER' in rules_hit('main.js', text)) is hit


def test_scope_broader_is_dropped_when_header_is_set(tmp_path: Path) -> None:
    (tmp_path / 'main.js').write_text(
        "navigator.serviceWorker.register('/js/sw.js', { scope: '/' });\n",
    )
    (tmp_path / 'server.js').write_text(
        "res.setHeader('Service-Worker-Allowed', '/');\n",
    )
    rules = {f.rule for f in scan_paths([tmp_path]).findings}
    assert 'SW-SCOPE-BROADER' not in rules


@pytest.mark.parametrize(
    ('filename', 'text', 'line'),
    [
        (
            '_headers',
            '/sw.js\n  Cache-Control: public, max-age=31536000, immutable\n',
            2,
        ),
        (
            'netlify.toml',
            (
                '[[headers]]\n  for = "/service-worker.js"\n'
                '  [headers.values]\n'
                '    Cache-Control = "max-age=86400"\n'
            ),
            4,
        ),
        (
            'vercel.json',
            (
                '{"headers": [{"source": "/sw.js", "headers": [\n'
                '  {"key": "Cache-Control", '
                '"value": "public, max-age=3600"}]}]}\n'
            ),
            2,
        ),
        (
            'nginx.conf',
            'location = /sw.js {\n    expires 1y;\n}\n',
            2,
        ),
    ],
)
def test_long_http_cache_on_service_worker_script(
    filename: str,
    text: str,
    line: int,
) -> None:
    assert lines_hit(filename, text, 'SW-HTTP-CACHED') == [line]


@pytest.mark.parametrize(
    ('filename', 'text'),
    [
        ('_headers', '/sw.js\n  Cache-Control: no-cache\n'),
        ('_headers', '/sw.js\n  Cache-Control: max-age=0\n'),
        (
            '_headers',
            (
                '/sw.js\n  Cache-Control: no-cache\n\n'
                '/assets/*\n  Cache-Control: max-age=31536000, immutable\n'
            ),
        ),
    ],
)
def test_revalidated_service_worker_script_is_clean(
    filename: str,
    text: str,
) -> None:
    assert 'SW-HTTP-CACHED' not in rules_hit(filename, text)


# -- caching and offline ------------------------------------------------------


def test_cache_opened_but_never_deleted_is_flagged() -> None:
    text = (
        'self.addEventListener("install", (e) => {\n'
        '  e.waitUntil(caches.open("static").then((c) => c.addAll(["/"])));\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'CACHE-NO-CLEANUP') == [2]


def test_workbox_cleanup_counts_as_cleanup() -> None:
    text = (
        'import { cleanupOutdatedCaches, precacheAndRoute } '
        "from 'workbox-precaching';\n"
        'cleanupOutdatedCaches();\n'
        'precacheAndRoute(self.__WB_MANIFEST);\n'
        'self.addEventListener("install", () => caches.open("x"));\n'
    )
    assert 'CACHE-NO-CLEANUP' not in rules_hit('sw.js', text)


def test_put_without_status_check_is_flagged() -> None:
    text = (
        'self.addEventListener("fetch", (e) => {\n'
        '  e.respondWith(fetch(e.request).then((res) => {\n'
        '    caches.open("rt").then((c) => c.put(e.request, res.clone()));\n'
        '    return res;\n'
        '  }));\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'CACHE-PUT-NO-STATUS-CHECK') == [3]


def test_runtime_put_with_no_entry_eviction_is_flagged() -> None:
    text = (
        'self.addEventListener("fetch", (e) => {\n'
        '  e.respondWith(fetch(e.request).then((res) => {\n'
        '    if (res.ok) caches.open("rt")'
        '.then((c) => c.put(e.request, res.clone()));\n'
        '    return res;\n'
        '  }));\n'
        '});\n'
        'self.addEventListener("activate", (e) => {\n'
        '  e.waitUntil(caches.keys()'
        '.then((ks) => ks.map((k) => caches.delete(k))));\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'CACHE-ENTRIES-UNBOUNDED') == [3]


def test_expiration_plugin_counts_as_entry_eviction() -> None:
    text = (
        "import { ExpirationPlugin } from 'workbox-expiration';\n"
        'self.addEventListener("fetch", (e) => {\n'
        '  if (res.ok) cache.put(e.request, res);\n'
        '});\n'
    )
    assert 'CACHE-ENTRIES-UNBOUNDED' not in rules_hit('sw.js', text)


def test_fetch_handler_without_navigation_branch_is_flagged() -> None:
    text = (
        'self.addEventListener("fetch", (e) => {\n'
        '  e.respondWith(caches.match(e.request)'
        '.then((r) => r || fetch(e.request)));\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'NAV-NO-FALLBACK') == [2]


@pytest.mark.parametrize(
    'marker',
    [
        'new NavigationRoute(createHandlerBoundToURL("/index.html"))',
        'if (request.destination === "document") {}',
        'setCatchHandler(({ request }) => caches.match("/offline.html"))',
    ],
)
def test_navigation_handling_markers_count(marker: str) -> None:
    text = (
        'self.addEventListener("fetch", (e) => {\n'
        '  e.respondWith(fetch(e.request));\n'
        '});\n'
        f'{marker}\n'
    )
    assert 'NAV-NO-FALLBACK' not in rules_hit('sw.js', text)


@pytest.mark.parametrize(
    'line',
    [
        "fetch(url, { mode: 'no-cors' })",
        'new CacheableResponsePlugin({ statuses: [0, 200] })',
    ],
)
def test_opaque_responses_cached(line: str) -> None:
    text = 'self.addEventListener("fetch", () => {});\n' + line + '\n'
    assert lines_hit('sw.js', text, 'OPAQUE-CACHED') == [2]


# -- security -----------------------------------------------------------------


@pytest.mark.parametrize(
    'text',
    [
        (
            "registerRoute(({ url }) => url.pathname.startsWith('/api/'),\n"
            '  new StaleWhileRevalidate());\n'
        ),
        (
            'runtimeCaching: [{\n'
            '  urlPattern: /^https:\\/\\/example\\.com\\/api\\/.*/i,\n'
            "  handler: 'NetworkFirst',\n"
            '}]\n'
        ),
    ],
)
def test_api_routes_runtime_cached_are_flagged(text: str) -> None:
    assert 'CACHE-API-ROUTE' in rules_hit('vite.config.ts', text)


def test_api_route_with_network_only_is_clean() -> None:
    text = (
        "registerRoute(({ url }) => url.pathname.startsWith('/api/'),\n"
        '  new NetworkOnly());\n'
    )
    assert 'CACHE-API-ROUTE' not in rules_hit('sw.js', text)


def test_credentialed_fetch_stored_in_cache_is_flagged() -> None:
    text = (
        'self.addEventListener("fetch", (e) => {\n'
        '  const res = await fetch(e.request, { credentials: "include" });\n'
        '  if (res.ok) await cache.put(e.request, res.clone());\n'
        '  cache.delete(old);\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'CACHE-AUTH-RESPONSE') == [2]


@pytest.mark.parametrize(
    ('option', 'want'),
    [('', [1]), ('  userVisibleOnly: true,\n', [])],
)
def test_push_subscribe_user_visible_only(
    option: str,
    want: list[int],
) -> None:
    text = (
        'await reg.pushManager.subscribe({\n'
        f'{option}'
        '  applicationServerKey: key,\n'
        '});\n'
    )
    assert lines_hit('push.ts', text, 'PUSH-NO-USERVISIBLE') == want


@pytest.mark.parametrize(
    ('text', 'line'),
    [
        ('Notification.requestPermission();\n', 1),
        (
            (
                'window.addEventListener("load", () => {\n'
                '  Notification.requestPermission();\n'
                '});\n'
            ),
            2,
        ),
        (
            (
                'document.addEventListener("DOMContentLoaded", '
                'async () => {\n'
                '  await reg.pushManager.subscribe('
                '{ userVisibleOnly: true });\n'
                '});\n'
            ),
            2,
        ),
    ],
)
def test_permission_prompt_without_gesture_is_flagged(
    text: str,
    line: int,
) -> None:
    assert lines_hit('app.js', text, 'PERMISSION-ON-LOAD') == [line]


def test_permission_prompt_in_click_handler_is_clean() -> None:
    text = (
        'button.addEventListener("click", async () => {\n'
        '  await Notification.requestPermission();\n'
        '});\n'
    )
    assert 'PERMISSION-ON-LOAD' not in rules_hit('app.js', text)


# -- manifest -----------------------------------------------------------------

GOOD_MANIFEST = {
    'id': '/',
    'name': 'Example',
    'short_name': 'Ex',
    'start_url': '/?source=pwa',
    'scope': '/',
    'display': 'standalone',
    'icons': [
        {'src': '/i192.png', 'sizes': '192x192', 'type': 'image/png'},
        {'src': '/i512.png', 'sizes': '512x512', 'type': 'image/png'},
        {
            'src': '/m512.png',
            'sizes': '512x512',
            'type': 'image/png',
            'purpose': 'maskable',
        },
    ],
}


def manifest_rules(**changes: object) -> set[str]:
    data = {**GOOD_MANIFEST, **changes}
    data = {k: v for k, v in data.items() if v is not None}
    return rules_hit('manifest.webmanifest', json.dumps(data, indent=2))


def test_good_manifest_is_clean() -> None:
    assert manifest_rules() == set()


@pytest.mark.parametrize(
    ('changes', 'rule'),
    [
        ({'name': None, 'short_name': None}, 'MANIFEST-MISSING-FIELD'),
        ({'start_url': None}, 'MANIFEST-MISSING-FIELD'),
        ({'display': None}, 'MANIFEST-MISSING-FIELD'),
        ({'icons': None}, 'MANIFEST-MISSING-FIELD'),
        ({'display': 'browser'}, 'MANIFEST-DISPLAY-NOT-INSTALLABLE'),
        ({'prefer_related_applications': True}, 'MANIFEST-PREFER-RELATED'),
        ({'id': None}, 'MANIFEST-NO-ID'),
        (
            {'start_url': '/app/', 'scope': '/admin/'},
            'MANIFEST-START-OUTSIDE-SCOPE',
        ),
        (
            {
                'icons': [
                    {'src': '/a.png', 'sizes': '192x192'},
                    {
                        'src': '/b.png',
                        'sizes': '512x512',
                        'purpose': 'any maskable',
                    },
                ],
            },
            'MANIFEST-ANY-MASKABLE',
        ),
        (
            {
                'icons': [
                    {'src': '/a.png', 'sizes': '192x192'},
                    {'src': '/b.png', 'sizes': '512x512'},
                ],
            },
            'MANIFEST-NO-MASKABLE',
        ),
        (
            {'icons': [{'src': '/a.png', 'sizes': '192x192'}]},
            'MANIFEST-ICON-SIZES',
        ),
    ],
)
def test_manifest_rule(changes: dict[str, object], rule: str) -> None:
    assert rule in manifest_rules(**changes)


@pytest.mark.parametrize(
    'changes',
    [
        {'display': 'browser', 'display_override': ['standalone']},
        {'start_url': '/#/today', 'scope': '/'},
        {'start_url': 'index.html', 'scope': './'},
    ],
)
def test_manifest_variants_that_are_fine(changes: dict[str, object]) -> None:
    assert manifest_rules(**changes) == set()


def test_manifest_finding_points_at_the_key_line() -> None:
    data = {**GOOD_MANIFEST, 'display': 'browser'}
    text = json.dumps(data, indent=2)
    want = text.splitlines().index('  "display": "browser",') + 1
    assert lines_hit(
        'manifest.webmanifest',
        text,
        'MANIFEST-DISPLAY-NOT-INSTALLABLE',
    ) == [want]


def test_invalid_manifest_json() -> None:
    assert lines_hit(
        'manifest.webmanifest',
        '{"name": "x",\n',
        'MANIFEST-INVALID',
    ) == [
        1,
    ]


def test_package_json_is_not_a_manifest() -> None:
    assert scan_text('package.json', '{"name": "x", "version": "1"}') == []


# -- html / iOS ---------------------------------------------------------------


@pytest.mark.parametrize(
    ('icon', 'want'),
    [
        ('', [2]),
        ('<link rel="apple-touch-icon" href="/apple-touch-icon.png">\n', []),
    ],
)
def test_apple_touch_icon(icon: str, want: list[int]) -> None:
    text = (
        f'<head>\n<link rel="manifest" href="/m.webmanifest">\n{icon}</head>\n'
    )
    assert lines_hit('index.html', text, 'NO-APPLE-TOUCH-ICON') == want


# -- cross-file rules ---------------------------------------------------------


@pytest.mark.parametrize(
    ('extra', 'want'),
    [('', [1]), ('await navigator.storage.persist();\n', [])],
)
def test_offline_data_and_persist(
    tmp_path: Path,
    extra: str,
    want: list[int],
) -> None:
    (tmp_path / 'sw.js').write_text(GOOD_SW)
    (tmp_path / 'db.ts').write_text(
        'const r = indexedDB.open("app", 1);\n' + extra,
    )
    found = [
        f.line
        for f in scan_paths([tmp_path]).findings
        if f.rule == 'STORAGE-NO-PERSIST' and f.path.endswith('db.ts')
    ]
    assert found == want


@pytest.mark.parametrize(
    'name',
    ['phone.spec.ts', 'db.test.js', 'tests/helpers.ts', 'e2e/setup.ts'],
)
def test_indexeddb_in_test_code_is_not_offline_data(
    tmp_path: Path,
    name: str,
) -> None:
    (tmp_path / 'sw.js').write_text(GOOD_SW)
    target = tmp_path / name
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text('const r = indexedDB.open("app");\n')
    rules = {f.rule for f in scan_paths([tmp_path]).findings}
    assert 'STORAGE-NO-PERSIST' not in rules


def test_indexeddb_without_service_worker_is_not_flagged(
    tmp_path: Path,
) -> None:
    (tmp_path / 'db.ts').write_text('const r = indexedDB.open("app", 1);\n')
    assert scan_paths([tmp_path]).findings == []


@pytest.mark.parametrize(
    ('ios_code', 'hit'),
    [
        ('const x = 1;\n', True),
        (
            'const ok = matchMedia("(display-mode: standalone)").matches;\n',
            False,
        ),
    ],
)
def test_beforeinstallprompt_needs_an_ios_path(
    tmp_path: Path,
    ios_code: str,
    *,
    hit: bool,
) -> None:
    (tmp_path / 'install.ts').write_text(
        'window.addEventListener("beforeinstallprompt", '
        '(e) => e.preventDefault());\n',
    )
    (tmp_path / 'ios.ts').write_text(ios_code)
    rules = {f.rule for f in scan_paths([tmp_path]).findings}
    assert ('INSTALL-PROMPT-ONLY' in rules) is hit


# -- plumbing -----------------------------------------------------------------


def test_suppression_comment_drops_the_line() -> None:
    text = (
        'self.addEventListener("install", (e) => {\n'
        '  e.waitUntil(caches.open("v1"));\n'
        '  self.skipWaiting(); // pwa-review: ignore -- '
        'single-page tool, no lazy chunks\n'
        '});\n'
    )
    assert 'SKIPWAITING-UNGATED' not in rules_hit('sw.js', text)


def test_node_modules_and_dist_are_skipped(tmp_path: Path) -> None:
    for d in ('node_modules/pkg', 'dist'):
        (tmp_path / d).mkdir(parents=True)
        (tmp_path / d / 'sw.js').write_text(SW_SKIP_IN_INSTALL)
    (tmp_path / 'app.js').write_text('console.log(1);\n')
    report = scan_paths([tmp_path])
    assert report.findings == []
    assert report.files_scanned == 1


def test_main_exit_codes(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'sw.js').write_text(SW_SKIP_IN_INSTALL)
    assert main([str(tmp_path)]) == EXIT_FINDINGS
    out = capsys.readouterr().out
    assert 'SKIPWAITING-UNGATED' in out
    assert 'finding(s) (' in out

    clean = tmp_path / 'clean'
    clean.mkdir()
    (clean / 'sw.js').write_text(GOOD_SW)
    assert main([str(clean)]) == EXIT_OK

    assert main([str(tmp_path / 'nope')]) == EXIT_UNUSABLE
    empty = tmp_path / 'empty'
    empty.mkdir()
    assert main([str(empty)]) == EXIT_UNUSABLE


def test_json_output(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'sw.js').write_text(SW_SKIP_IN_INSTALL)
    main([str(tmp_path), '--json'])
    data = json.loads(capsys.readouterr().out)
    assert data['files_scanned'] == 1
    assert {'rule', 'area', 'severity', 'path', 'line', 'fix', 'ref'} <= set(
        data['findings'][0],
    )


def test_min_severity_filters(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    (tmp_path / 'index.html').write_text(
        '<link rel="manifest" href="/m.json">\n',
    )
    assert main([str(tmp_path), '--min-severity', 'medium']) == EXIT_OK
    assert '0 finding(s)' in capsys.readouterr().out


# -- regressions from code review ----------------------------------------


@pytest.mark.parametrize(
    'display',
    [['standalone'], {'mode': 'standalone'}, 3],
)
def test_non_string_display_does_not_crash(display: object) -> None:
    assert 'MANIFEST-DISPLAY-NOT-INSTALLABLE' in manifest_rules(
        display=display,
    )


def test_manifest_with_utf8_bom_is_valid() -> None:
    text = '\ufeff' + json.dumps(GOOD_MANIFEST, indent=2)
    assert scan_text('manifest.webmanifest', text) == []


@pytest.mark.parametrize(
    ('name', 'text'),
    [
        ('db.ts', 'const r = indexedDB.open("x"); // pwa-review: ignore\n'),
        (
            'install.ts',
            (
                'addEventListener("beforeinstallprompt", f); '
                '// pwa-review: ignore\n'
            ),
        ),
    ],
)
def test_suppression_applies_to_cross_file_rules(
    tmp_path: Path,
    name: str,
    text: str,
) -> None:
    (tmp_path / 'sw.js').write_text(GOOD_SW)
    (tmp_path / name).write_text(text)
    assert scan_paths([tmp_path]).findings == []


@pytest.mark.parametrize(
    'line',
    [
        (
            "button.addEventListener('click', () => "
            'Notification.requestPermission());'
        ),
        '<button onClick={() => Notification.requestPermission()}>On</button>',
    ],
)
def test_one_line_gesture_handler_is_not_on_load(line: str) -> None:
    assert 'PERMISSION-ON-LOAD' not in rules_hit('app.tsx', line + '\n')


def test_indexeddb_put_in_sw_is_not_a_cache_put() -> None:
    text = (
        'self.addEventListener("fetch", (e) => {\n'
        '  tx.objectStore("outbox").put(note);\n'
        '  fetch(url, { credentials: "include" });\n'
        '});\n'
    )
    rules = rules_hit('sw.js', text)
    assert not rules & {
        'CACHE-PUT-NO-STATUS-CHECK',
        'CACHE-ENTRIES-UNBOUNDED',
        'CACHE-AUTH-RESPONSE',
    }


def test_put_on_awaited_caches_open_is_a_cache_put() -> None:
    text = (
        'self.addEventListener("fetch", (e) => {\n'
        '  e.respondWith(fetch(e.request).then(async (res) => {\n'
        '    await (await caches.open("rt")).put(e.request, res.clone());\n'
        '    return res;\n'
        '  }));\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'CACHE-PUT-NO-STATUS-CHECK') == [3]


def test_authorization_guard_that_skips_caching_is_clean() -> None:
    text = (
        'self.addEventListener("fetch", (e) => {\n'
        "  if (e.request.headers.has('Authorization')) return;\n"
        '  e.respondWith(fetch(e.request).then((res) => {\n'
        '    if (res.ok) cache.put(e.request, res.clone());\n'
        '    cache.delete(old);\n'
        '    return res;\n'
        '  }));\n'
        '});\n'
    )
    assert 'CACHE-AUTH-RESPONSE' not in rules_hit('sw.js', text)


@pytest.mark.parametrize(
    'name',
    ['ssr-manifest.json', 'asset-manifest.json', '.vite/manifest.json'],
)
def test_build_manifests_are_not_web_app_manifests(name: str) -> None:
    assert scan_text(name, '{"index.html": {"file": "a.js"}}') == []


def test_extension_manifest_json_is_not_a_web_app_manifest() -> None:
    text = '{"manifest_version": 3, "name": "ext", "icons": {}}'
    assert scan_text('manifest.json', text) == []


def test_subscribe_options_defined_above_the_call() -> None:
    text = (
        'const opts = {\n'
        '  userVisibleOnly: true,\n'
        '  applicationServerKey: key,\n'
        '};\n'
        'button.onclick = () => reg.pushManager.subscribe(opts);\n'
    )
    assert 'PUSH-NO-USERVISIBLE' not in rules_hit('push.js', text)


def test_install_skip_right_after_message_listener_is_ungated() -> None:
    text = (
        'self.addEventListener("message", (e) => console.log(e.data));\n'
        '\n'
        'self.addEventListener("install", (e) => {\n'
        '  self.skipWaiting();\n'
        '  e.waitUntil(Promise.resolve());\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'SKIPWAITING-UNGATED') == [4]


def test_service_worker_allowed_in_a_comment_does_not_count(
    tmp_path: Path,
) -> None:
    (tmp_path / 'main.js').write_text(
        '// TODO: set Service-Worker-Allowed in the headers\n'
        "navigator.serviceWorker.register('/js/sw.js', { scope: '/' });\n",
    )
    rules = {f.rule for f in scan_paths([tmp_path]).findings}
    assert 'SW-SCOPE-BROADER' in rules


def test_map_delete_is_not_cache_entry_eviction() -> None:
    text = (
        'const inflight = new Map();\n'
        'self.addEventListener("fetch", (e) => {\n'
        '  inflight.delete(e.request.url);\n'
        '  if (res.ok) cache.put(e.request, res.clone());\n'
        '});\n'
    )
    assert lines_hit('sw.js', text, 'CACHE-ENTRIES-UNBOUNDED') == [4]


@pytest.mark.parametrize(
    'icons',
    [
        [
            {'src': '/a.png', 'sizes': '192x192'},
            {'src': '/b.png', 'sizes': '512x256'},
        ],
        [{'src': '/a.svg', 'sizes': 'any', 'type': 'image/svg+xml'}],
    ],
)
def test_icon_sizes_need_square_192_and_512(icons: list[object]) -> None:
    assert 'MANIFEST-ICON-SIZES' in manifest_rules(icons=icons)


def test_service_worker_allowed_in_hosting_config_counts(
    tmp_path: Path,
) -> None:
    (tmp_path / 'main.js').write_text(
        "navigator.serviceWorker.register('/js/sw.js', { scope: '/' });\n",
    )
    (tmp_path / '_headers').write_text(
        '/js/sw.js\n  Service-Worker-Allowed: /\n',
    )
    rules = {f.rule for f in scan_paths([tmp_path]).findings}
    assert 'SW-SCOPE-BROADER' not in rules
