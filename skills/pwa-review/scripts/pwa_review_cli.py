#!/usr/bin/env python3
"""Greppable half of the pwa-review checklist.

Reads service worker scripts, the page code that registers them, web app
manifests, HTML heads and the hosting config that serves sw.js. Each rule is
a shape that is wrong on its face (skipWaiting with no message gate, a cache
that is opened but never deleted, a manifest missing an installability field)
or a pair of facts across files that disagree (IndexedDB used offline with no
persist() call anywhere). A hit is a lead with a file:line, an area, a fix and
a primary-source link -- not a verdict.

Stdlib only, so it runs anywhere `python3` does. There is no JS parser: rules
read lines and small windows around them, which is enough for formatted code
and wrong for minified bundles. The playbook does the reading.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING
from urllib.parse import urljoin, urlsplit

if TYPE_CHECKING:
    from collections.abc import Iterable, Iterator, Sequence

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_UNUSABLE = 2

LIFECYCLE = 'Lifecycle and updates'
CACHING = 'Caching and offline'
STORAGE = 'Storage and eviction'
INSTALL = 'Manifest and install'
SECURITY = 'Security and privacy'

AREAS = {
    LIFECYCLE: 'references/lifecycle-and-updates.md',
    CACHING: 'references/caching-and-offline.md',
    STORAGE: 'references/storage-and-eviction.md',
    INSTALL: 'references/manifest-and-install.md',
    SECURITY: 'references/security-and-testing.md',
}

SEVERITIES = ('high', 'medium', 'low')
SUPPRESS = 'pwa-review: ignore'
MAX_FILE_BYTES = 1_000_000
SNIPPET_CHARS = 120

MDN = 'https://developer.mozilla.org/en-US/docs/Web/'
LIFECYCLE_ARTICLE = 'https://web.dev/articles/service-worker-lifecycle'
INSTALL_CRITERIA = 'https://web.dev/articles/install-criteria'
MANIFEST_SPEC = 'https://www.w3.org/TR/appmanifest/'
INSTALLABLE_DISPLAYS = frozenset(
    {'fullscreen', 'standalone', 'minimal-ui', 'window-controls-overlay'},
)

SKIPPED_DIRECTORIES = frozenset(
    {
        '.git',
        'node_modules',
        'dist',
        'build',
        'out',
        '.next',
        '.nuxt',
        '.output',
        '.svelte-kit',
        '.vite',
        'coverage',
        'test-results',
        'playwright-report',
        '__pycache__',
        '.venv',
    },
)


class PwaReviewError(Exception):
    """The input can't be scanned at all, as opposed to being bad."""


@dataclass(frozen=True)
class Rule:
    """One check and what to do about a hit."""

    id: str
    area: str
    severity: str
    message: str
    fix: str
    ref: str


@dataclass(frozen=True)
class Finding:
    """A rule hit at a place in a file."""

    rule: str
    area: str
    severity: str
    path: str
    line: int
    message: str
    fix: str
    ref: str
    snippet: str


@dataclass
class Report:
    """Every finding, plus the count of files read."""

    findings: list[Finding] = field(default_factory=list)
    files_scanned: int = 0


RULES: dict[str, Rule] = {
    rule.id: rule
    for rule in (
        Rule(
            'SKIPWAITING-UNGATED',
            LIFECYCLE,
            'medium',
            'skipWaiting runs unconditionally: the new worker takes over '
            'pages that were loaded by the old one',
            'Wait for the user: post a message from the page ("Reload to '
            'update") and call skipWaiting() in a message handler, then '
            'reload on controllerchange. Keep it only if old pages never '
            'lazy-load assets or call APIs the new worker changed, and say '
            'so.',
            f'{LIFECYCLE_ARTICLE}#skip_the_waiting_phase',
        ),
        Rule(
            'INSTALL-NO-WAITUNTIL',
            LIFECYCLE,
            'low',
            'install handler without event.waitUntil: install can finish '
            'before the precache is written',
            'Wrap the precache in event.waitUntil(...) so a failed addAll '
            'fails the install and the old worker stays.',
            f'{MDN}API/Service_Worker_API/Using_Service_Workers'
            '#install_and_activate_populating_your_cache',
        ),
        Rule(
            'SW-URL-VERSIONED',
            LIFECYCLE,
            'medium',
            'service worker registered at a versioned URL: a page cached by '
            'the old worker keeps registering the old script',
            'Keep one stable URL (/sw.js) and change its bytes; put the '
            'version in a constant inside the script.',
            f'{LIFECYCLE_ARTICLE}#avoid-url-change',
        ),
        Rule(
            'UPDATEVIACACHE-ALL',
            LIFECYCLE,
            'medium',
            "updateViaCache: 'all' lets the HTTP cache answer update checks "
            'for sw.js and its imports',
            "Drop the option (default 'imports') or use 'none'.",
            f'{MDN}API/ServiceWorkerContainer/register#updateviacache',
        ),
        Rule(
            'SW-SCOPE-BROADER',
            LIFECYCLE,
            'high',
            "scope is wider than the script's directory and no "
            'Service-Worker-Allowed header was found: registration fails',
            'Serve sw.js from the root, or send Service-Worker-Allowed: '
            '<scope> on the sw.js response.',
            f'{MDN}API/ServiceWorkerContainer/register'
            '#using_service-worker-allowed_to_increase_service_worker_scope',
        ),
        Rule(
            'SW-HTTP-CACHED',
            LIFECYCLE,
            'medium',
            'sw.js is served with a long HTTP cache lifetime: clients that '
            'revalidate via the HTTP cache see the old worker',
            'Serve sw.js (and anything it importScripts) with '
            'Cache-Control: no-cache or max-age=0; keep long max-age for '
            'hashed assets only.',
            'https://developer.chrome.com/blog/fresher-sw',
        ),
        Rule(
            'CACHE-NO-CLEANUP',
            CACHING,
            'medium',
            'caches are opened but never deleted: every old version stays on '
            'disk and in quota',
            'Version the cache name and, in activate, delete every key from '
            'caches.keys() not in the current set (Workbox: '
            'cleanupOutdatedCaches()).',
            f'{MDN}API/Service_Worker_API/Using_Service_Workers'
            '#deleting_old_caches',
        ),
        Rule(
            'CACHE-ENTRIES-UNBOUNDED',
            STORAGE,
            'low',
            'runtime cache.put with no entry eviction: Cache entries never '
            'expire, so the cache only grows',
            'Cap it: delete the oldest keys past N entries, or Workbox '
            'ExpirationPlugin({ maxEntries, maxAgeSeconds, '
            'purgeOnQuotaError: true }).',
            'https://www.w3.org/TR/service-workers/#cache-lifetimes',
        ),
        Rule(
            'CACHE-PUT-NO-STATUS-CHECK',
            CACHING,
            'medium',
            'cache.put of a network response without checking response.ok: '
            '404s, 500s and opaque errors get cached',
            'Only put when response.ok (or response.status === 200); a cached '
            'error under cache-first breaks the page until the cache is '
            'cleared.',
            'https://developer.chrome.com/docs/workbox/'
            'caching-resources-during-runtime#opaque_responses',
        ),
        Rule(
            'NAV-NO-FALLBACK',
            CACHING,
            'medium',
            'fetch handler has no navigation branch: an offline navigation '
            'gets the browser error page',
            "Handle request.mode === 'navigate' separately: network first "
            '(or cached app shell for SPAs) with a precached offline page as '
            'the fallback.',
            'https://web.dev/articles/offline-fallback-page',
        ),
        Rule(
            'OPAQUE-CACHED',
            STORAGE,
            'medium',
            'opaque (no-cors, status 0) responses are cached: each costs '
            'about 7 MB of quota in Chrome and may be an error',
            'Request with CORS so the status is readable; if opaque is '
            'unavoidable, use network-first or stale-while-revalidate, never '
            'cache-first, and cap the entries.',
            'https://developer.chrome.com/docs/workbox/'
            'understanding-storage-quota',
        ),
        Rule(
            'CACHE-API-ROUTE',
            SECURITY,
            'high',
            'API route runtime-cached: per-user responses persist on the '
            'device and outlive logout (Cache ignores Cache-Control)',
            'Use NetworkOnly for authenticated APIs. Cache only public, '
            'non-personal GETs, and delete those caches on logout.',
            f'{MDN}API/Cache',
        ),
        Rule(
            'CACHE-AUTH-RESPONSE',
            SECURITY,
            'high',
            'service worker stores responses to credentialed requests: '
            'private data lands in Cache Storage',
            'Never put responses fetched with credentials or an '
            'Authorization header; keep private data in a store the app '
            'wipes on logout.',
            f'{MDN}API/Cache',
        ),
        Rule(
            'PUSH-NO-USERVISIBLE',
            SECURITY,
            'medium',
            'pushManager.subscribe without userVisibleOnly: true: Chrome and '
            'Edge reject the subscription',
            'Pass { userVisibleOnly: true, applicationServerKey } and show a '
            'notification for every push.',
            f'{MDN}API/PushManager/subscribe#uservisibleonly',
        ),
        Rule(
            'PERMISSION-ON-LOAD',
            SECURITY,
            'medium',
            'notification permission or push subscription requested on load, '
            'not from a user gesture (iOS requires one)',
            'Ask from a click handler after explaining why; iOS Home Screen '
            'apps only allow the request in response to direct user '
            'interaction.',
            f'{MDN}API/PushManager/subscribe#responding_to_user_gestures',
        ),
        Rule(
            'STORAGE-NO-PERSIST',
            STORAGE,
            'low',
            'offline data in IndexedDB with no navigator.storage.persist(): '
            'it is best-effort and can be evicted',
            'Call navigator.storage.persist() once the user relies on offline '
            'data (Safari grants it by heuristics such as Home Screen use), '
            'check estimate(), and keep unsent writes recoverable from the '
            'server.',
            f'{MDN}API/StorageManager/persist',
        ),
        Rule(
            'MANIFEST-INVALID',
            INSTALL,
            'high',
            'manifest is not valid JSON: the browser ignores it',
            'Fix the JSON; serve it as application/manifest+json.',
            f'{MANIFEST_SPEC}#using-a-link-element-to-link-to-a-manifest',
        ),
        Rule(
            'MANIFEST-MISSING-FIELD',
            INSTALL,
            'medium',
            'manifest lacks a field Chrome needs to install the app',
            'Add name or short_name, start_url, display and icons (192 and '
            '512 px).',
            INSTALL_CRITERIA,
        ),
        Rule(
            'MANIFEST-ICON-SIZES',
            INSTALL,
            'medium',
            'manifest icons lack a 192px or a 512px size',
            'Ship both 192x192 and 512x512 PNGs (purpose any).',
            INSTALL_CRITERIA,
        ),
        Rule(
            'MANIFEST-DISPLAY-NOT-INSTALLABLE',
            INSTALL,
            'medium',
            'display is not fullscreen, standalone, minimal-ui or '
            'window-controls-overlay: Chrome will not offer install',
            'Use "display": "standalone" (iOS Web Push also needs '
            'standalone or fullscreen).',
            INSTALL_CRITERIA,
        ),
        Rule(
            'MANIFEST-PREFER-RELATED',
            INSTALL,
            'medium',
            'prefer_related_applications is true: Chrome points users at the '
            'store app instead of installing',
            'Remove it or set it to false.',
            INSTALL_CRITERIA,
        ),
        Rule(
            'MANIFEST-NO-ID',
            INSTALL,
            'low',
            'no id: the app identity is its start_url, so changing start_url '
            'later makes a different app',
            'Pin "id" (e.g. "/") before users install.',
            f'{MANIFEST_SPEC}#id-member',
        ),
        Rule(
            'MANIFEST-START-OUTSIDE-SCOPE',
            INSTALL,
            'medium',
            'start_url is outside scope: the browser drops the declared scope',
            'Put start_url inside scope (or widen scope, usually to "/").',
            f'{MANIFEST_SPEC}#scope-member',
        ),
        Rule(
            'MANIFEST-ANY-MASKABLE',
            INSTALL,
            'low',
            'an icon declares purpose "any maskable": padded art shows small '
            'where a plain icon is used',
            'Ship separate files: one purpose any, one purpose maskable.',
            'https://web.dev/articles/maskable-icon#how',
        ),
        Rule(
            'MANIFEST-NO-MASKABLE',
            INSTALL,
            'low',
            'no maskable icon: Android launchers shrink the icon onto a white '
            'shape',
            'Add a purpose "maskable" 512px icon with the art inside the '
            'centre 40%-radius safe zone.',
            f'{MANIFEST_SPEC}#icon-masks',
        ),
        Rule(
            'NO-APPLE-TOUCH-ICON',
            INSTALL,
            'low',
            'page links a manifest but no apple-touch-icon',
            'Add <link rel="apple-touch-icon" href="/apple-touch-icon.png"> '
            '(180x180, opaque): it takes precedence over manifest icons on '
            'iOS, and Safari before 15.4 ignores manifest icons.',
            'https://webkit.org/blog/12445/new-webkit-features-in-safari-15-4/'
            '#web-apps',
        ),
        Rule(
            'INSTALL-PROMPT-ONLY',
            INSTALL,
            'low',
            'install UI hangs on beforeinstallprompt, which iOS, Safari and '
            'Firefox never fire',
            'Detect installed state with (display-mode: standalone) / '
            'navigator.standalone and show Share > Add to Home Screen '
            'instructions on iOS.',
            f'{MDN}Progressive_web_apps/Guides/Making_PWAs_installable'
            '#triggering_the_install_prompt',
        ),
    )
}


def _c(pattern: str, flags: int = 0) -> re.Pattern[str]:
    return re.compile(pattern, flags)


JS = 'js'
MANIFEST = 'manifest'
HTML = 'html'
CONFIG = 'config'

JS_SUFFIXES = frozenset(
    {'.js', '.mjs', '.cjs', '.ts', '.mts', '.cts', '.tsx', '.jsx'},
)
CONFIG_NAMES = frozenset(
    {
        '_headers',
        'netlify.toml',
        'vercel.json',
        'firebase.json',
        'serve.json',
        'staticwebapp.config.json',
        '.htaccess',
        'Caddyfile',
    },
)
MANIFEST_NAME = _c(r'^(?:site\.|app\.|web\.)?manifest\.json$', re.IGNORECASE)


def file_kind(path: Path) -> str | None:
    """Which rule set reads this file, if any."""
    name = path.name
    if name in CONFIG_NAMES or path.suffix == '.conf':
        return CONFIG
    if name.endswith(('.d.ts', '.min.js')):
        return None
    if path.suffix in JS_SUFFIXES:
        return JS
    if path.suffix == '.webmanifest' or MANIFEST_NAME.search(name):
        return MANIFEST
    if path.suffix in {'.html', '.htm'}:
        return HTML
    return None


SW_MARKER = _c(
    r'self\.addEventListener\(\s*[\'"](?:install|activate|fetch|push)'
    r'|\baddEventListener\(\s*[\'"]fetch[\'"]'
    r'|\bimportScripts\(|from\s+[\'"]workbox-|\bworkbox\.(?:routing|precaching)'
    r'|self\.__WB_MANIFEST|\bself\.on(?:install|activate|fetch)\s*=',
)
SKIP_WAITING_CALL = _c(r'\bskipWaiting\(\s*\)')
AUTO_UPDATE_CONFIG = _c(
    r'registerType\s*:\s*[\'"]autoUpdate[\'"]|\bskipWaiting\s*:\s*true',
)
MESSAGE_LISTENER = _c(
    r'addEventListener\(\s*[\'"]message[\'"]|\bonmessage\s*=',
)
INSTALL_LISTENER = _c(
    r'addEventListener\(\s*[\'"]install[\'"]|\boninstall\s*=',
)
CACHES_OPEN = _c(r'\bcaches\.open\(')
CACHES_CLEANUP = _c(r'\bcaches\.delete\(|\bcleanupOutdatedCaches\b')
CACHE_PUT = _c(
    r'\b(?:\w*[cC]ache\w*|c)\.put\(|caches\.open\([^)]*\)\)\.put\(',
)
STATUS_CHECK = _c(
    r'\.ok\b|\.status\s*[=!]==?\s*200|\.status\s*[<>]|statuses\s*:'
    r'|\.type\s*[=!]==?\s*[\'"]basic',
)
ENTRY_EVICTION = _c(r'ExpirationPlugin|maxEntries|maxAgeSeconds')
DELETE_CALL = _c(r'\b(\w*[cC]ache\w*|c)\.delete\(')
RESPOND_WITH = _c(r'\brespondWith\(')
NAV_MARKER = _c(
    r'[\'"]navigate[\'"]|NavigationRoute|navigateFallback'
    r'|createHandlerBoundToURL|setCatchHandler'
    r'|destination\s*[=!]==?\s*[\'"]document',
)
NO_CORS = _c(r'mode\s*:\s*[\'"]no-cors[\'"]')
STATUS_ZERO = _c(r'statuses\s*:\s*\[\s*0\b')
API_PATH = _c(r'/api\b')
ROUTE_CONTEXT = _c(r'registerRoute\(|urlPattern\s*:')
CACHING_STRATEGY = _c(r'\b(?:CacheFirst|StaleWhileRevalidate|NetworkFirst)\b')
CREDENTIALED = _c(
    r'credentials\s*:\s*[\'"]include[\'"]|[\'"]authorization[\'"]',
    re.IGNORECASE,
)
GUARD = _c(r'^\s*(?:if|else\s+if)\s*\(')
SETS_HEADER = _c(
    r'setHeader\(|writeHead\(|\.header\(|\.set\(|headers\b',
    re.IGNORECASE,
)
COMMENT_LINE = _c(r'^\s*(?://|/?\*|<!--)')
WEB_MANIFEST_KEYS = frozenset(
    {'name', 'short_name', 'start_url', 'display', 'icons', 'scope'},
)
HANDLER_START = _c(r'addEventListener\(|\bon\w+\s*=')
PUSH_SUBSCRIBE = _c(r'pushManager\.subscribe\(')
USER_VISIBLE = _c(r'userVisibleOnly\s*:\s*true')
PERMISSION_CALL = _c(
    r'Notification\.requestPermission\(|pushManager\.subscribe\(',
)
LOAD_LISTENER = _c(
    r'addEventListener\(\s*[\'"](?:load|DOMContentLoaded)[\'"]',
)
GESTURE = _c(
    r'addEventListener\(\s*[\'"](?:click|submit|pointerup|keydown|touchend)'
    r'[\'"]|\bon[Cc]lick\b|\bonSubmit\b',
)
UPDATE_VIA_CACHE_ALL = _c(r'updateViaCache\s*:\s*[\'"]all[\'"]')
REGISTER_ARGS = _c(r'\.register\(([^)\n]*)')
SW_NAME = r'(?:sw|service-?worker)'
VERSIONED_SW = _c(
    rf'{SW_NAME}[^`\'"]*\?(?:v|ver|version|hash|build)='
    rf'|{SW_NAME}\.js[`\'"]\s*\+'
    rf'|{SW_NAME}[^`\'"]*\$\{{'
    rf'|{SW_NAME}[.-](?:[0-9a-f]{{6,}}|v\d+)\.js',
)
REGISTER_WITH_SCOPE = _c(
    r'\.register\(\s*[`\'"]([^`\'"]+)[`\'"]\s*,\s*\{[^}]*'
    r'scope\s*:\s*[`\'"]([^`\'"]+)',
)
SW_ALLOWED = _c(r'service-worker-allowed', re.IGNORECASE)
SW_FILE_MENTION = _c(rf'(?:^|[/"\'\s=]){SW_NAME}\.js\b')
LONG_CACHE = _c(
    r'max-age\s*=\s*[1-9]|\bimmutable\b|\bexpires\s+(?!off\b|-1\b|0\b|epoch\b)\S',
    re.IGNORECASE,
)
HEADER_BLOCK_START = _c(r'^\s*/|\bfor\s*=|"source"\s*:')
MANIFEST_LINK = _c(r'rel\s*=\s*[\'"]?manifest\b', re.IGNORECASE)
IDB_MARKER = _c(
    r'\bindexedDB\.open\(|\bopenDB\(|\bnew Dexie\(|\blocalforage\b',
)
PERSIST_CALL = _c(r'storage\.persist\(')
TEST_PATH = _c(
    r'\.(?:spec|test)\.[cm]?[jt]sx?$|(?:^|[/\\])(?:tests?|e2e|__tests__)[/\\]',
)
BIP_MARKER = _c(r'beforeinstallprompt')
IOS_INSTALL_MARKER = _c(
    r'display-mode|navigator\.standalone|\biOS\b|iPhone|iPad'
    r'|Add to Home Screen',
)


def _finding(rule_id: str, path: str, line: int, text: str) -> Finding:
    rule = RULES[rule_id]
    return Finding(
        rule=rule.id,
        area=rule.area,
        severity=rule.severity,
        path=path,
        line=line,
        message=rule.message,
        fix=rule.fix,
        ref=rule.ref,
        snippet=text.strip()[:SNIPPET_CHARS],
    )


def _first(lines: Sequence[str], pattern: re.Pattern[str]) -> int | None:
    for index, line in enumerate(lines):
        if pattern.search(line):
            return index
    return None


def _window(
    lines: Sequence[str],
    index: int,
    before: int,
    after: int,
) -> str:
    return '\n'.join(lines[max(0, index - before) : index + after + 1])


def _in_message_handler(lines: Sequence[str], i: int) -> bool:
    """Whether the nearest handler opened at or above line i is `message`."""
    for j in range(i, max(-1, i - 15), -1):
        if HANDLER_START.search(lines[j]):
            return bool(MESSAGE_LISTENER.search(lines[j]))
    return False


def _sw_lifecycle_hits(
    lines: Sequence[str],
    text: str,
) -> Iterator[tuple[str, int]]:
    for i, line in enumerate(lines):
        if SKIP_WAITING_CALL.search(line) and not _in_message_handler(
            lines,
            i,
        ):
            yield 'SKIPWAITING-UNGATED', i
    install = _first(lines, INSTALL_LISTENER)
    if install is not None and 'waitUntil(' not in text:
        yield 'INSTALL-NO-WAITUNTIL', install
    opened = _first(lines, CACHES_OPEN)
    if opened is not None and not CACHES_CLEANUP.search(text):
        yield 'CACHE-NO-CLEANUP', opened
    responds = _first(lines, RESPOND_WITH)
    if responds is not None and not NAV_MARKER.search(text):
        yield 'NAV-NO-FALLBACK', responds


def _sw_hits(lines: Sequence[str], text: str) -> Iterator[tuple[str, int]]:
    """File-level rules for a service worker script."""
    yield from _sw_lifecycle_hits(lines, text)
    puts = [i for i, line in enumerate(lines) if CACHE_PUT.search(line)]
    for i in puts:
        if not STATUS_CHECK.search(_window(lines, i, 6, 0)):
            yield 'CACHE-PUT-NO-STATUS-CHECK', i
    evicts = ENTRY_EVICTION.search(text) or any(
        name != 'caches' for name in DELETE_CALL.findall(text)
    )
    if puts and not evicts:
        yield 'CACHE-ENTRIES-UNBOUNDED', puts[0]
    for i, line in enumerate(lines):
        if NO_CORS.search(line):
            yield 'OPAQUE-CACHED', i
        if (
            CREDENTIALED.search(line)
            and not GUARD.search(line)
            and any(i <= p <= i + 8 for p in puts)
        ):
            yield 'CACHE-AUTH-RESPONSE', i


def _api_route_cached(lines: Sequence[str], i: int) -> bool:
    if not API_PATH.search(lines[i]):
        return False
    if not ROUTE_CONTEXT.search(_window(lines, i, 1, 0)):
        return False
    return bool(CACHING_STRATEGY.search(_window(lines, i, 0, 4)))


def _permission_on_load(lines: Sequence[str], i: int) -> bool:
    line = lines[i]
    if GESTURE.search(line):
        return False
    if not line[:1].isspace():
        return True
    for j in range(i - 1, max(-1, i - 6), -1):
        if GESTURE.search(lines[j]):
            return False
        if LOAD_LISTENER.search(lines[j]):
            return True
    return False


def _scope_broader(line: str) -> bool:
    match = REGISTER_WITH_SCOPE.search(line)
    if not match:
        return False
    script, scope = match.groups()
    if not (script.startswith('/') and scope.startswith('/')):
        return False
    directory = script.rsplit('/', 1)[0] + '/'
    return not scope.startswith(directory)


def _js_hits(lines: Sequence[str]) -> Iterator[tuple[str, int]]:
    """Line rules for any JS/TS: page code, build config and SW alike."""
    for i, line in enumerate(lines):
        if AUTO_UPDATE_CONFIG.search(line):
            yield 'SKIPWAITING-UNGATED', i
        if UPDATE_VIA_CACHE_ALL.search(line):
            yield 'UPDATEVIACACHE-ALL', i
        register = REGISTER_ARGS.search(line)
        if register and VERSIONED_SW.search(register.group(1)):
            yield 'SW-URL-VERSIONED', i
        if _scope_broader(line):
            yield 'SW-SCOPE-BROADER', i
        if STATUS_ZERO.search(line):
            yield 'OPAQUE-CACHED', i
        if _api_route_cached(lines, i):
            yield 'CACHE-API-ROUTE', i
        if PUSH_SUBSCRIBE.search(line) and not USER_VISIBLE.search(
            _window(lines, i, 6, 5),
        ):
            yield 'PUSH-NO-USERVISIBLE', i
        if PERMISSION_CALL.search(line) and _permission_on_load(lines, i):
            yield 'PERMISSION-ON-LOAD', i


def _header_hits(lines: Sequence[str]) -> Iterator[tuple[str, int]]:
    """A long cache lifetime in the block that names sw.js."""
    for i, line in enumerate(lines):
        if not SW_FILE_MENTION.search(line):
            continue
        for j in range(i, min(len(lines), i + 7)):
            current = lines[j]
            if j > i and (
                not current.strip()
                or current.strip() == '}'
                or HEADER_BLOCK_START.search(current)
            ):
                break
            if LONG_CACHE.search(current):
                yield 'SW-HTTP-CACHED', j
                break


def _key_line(lines: Sequence[str], key: str) -> int:
    pattern = _c(rf'^\s*"{re.escape(key)}"\s*:')
    found = _first(lines, pattern)
    return 0 if found is None else found


def _purposes(icon: object) -> set[str]:
    if not isinstance(icon, dict):
        return set()
    return set(str(icon.get('purpose', 'any')).split())


def _sizes(icons: list[object]) -> set[str]:
    tokens: set[str] = set()
    for icon in icons:
        if isinstance(icon, dict):
            tokens.update(str(icon.get('sizes', '')).lower().split())
    return tokens


def _within_scope(start_url: str, scope: str) -> bool:
    base = 'https://app.invalid/'
    start = urlsplit(urljoin(base, start_url))
    bound = urlsplit(urljoin(base, scope))
    return start.netloc == bound.netloc and start.path.startswith(bound.path)


def _icon_hits(
    lines: Sequence[str],
    icons: object,
) -> Iterator[tuple[str, int]]:
    if not (isinstance(icons, list) and icons):
        return
    line = _key_line(lines, 'icons')
    sizes = _sizes(icons)
    if not {'192x192', '512x512'} <= sizes:
        yield 'MANIFEST-ICON-SIZES', line
    purposes = [_purposes(icon) for icon in icons]
    if any({'any', 'maskable'} <= p for p in purposes):
        yield 'MANIFEST-ANY-MASKABLE', line
    if not any('maskable' in p for p in purposes):
        yield 'MANIFEST-NO-MASKABLE', line


def _manifest_hits(
    lines: Sequence[str],
    text: str,
    *,
    by_extension: bool,
) -> Iterator[tuple[str, int]]:
    """Matched by name only (manifest.json), non-manifest JSON is skipped."""
    try:
        data = json.loads(text.removeprefix('\ufeff'))
    except ValueError as error:
        lineno = error.lineno if isinstance(error, json.JSONDecodeError) else 1
        yield 'MANIFEST-INVALID', min(lineno, max(len(lines), 1)) - 1
        return
    if not isinstance(data, dict):
        yield 'MANIFEST-INVALID', 0
        return
    if 'manifest_version' in data or not (
        by_extension or WEB_MANIFEST_KEYS.intersection(data)
    ):
        return
    yield from _member_hits(lines, data)
    yield from _icon_hits(lines, data.get('icons'))


def _member_hits(
    lines: Sequence[str],
    data: dict[str, object],
) -> Iterator[tuple[str, int]]:
    if not (data.get('name') or data.get('short_name')):
        yield 'MANIFEST-MISSING-FIELD', 0
    for key in ('start_url', 'display', 'icons'):
        if not data.get(key):
            yield 'MANIFEST-MISSING-FIELD', 0
    display = data.get('display')
    overrides = data.get('display_override') or []
    if (
        display
        and not (isinstance(display, str) and display in INSTALLABLE_DISPLAYS)
        and not (
            isinstance(overrides, list)
            and INSTALLABLE_DISPLAYS.intersection(map(str, overrides))
        )
    ):
        yield 'MANIFEST-DISPLAY-NOT-INSTALLABLE', _key_line(lines, 'display')
    if data.get('prefer_related_applications') is True:
        yield (
            'MANIFEST-PREFER-RELATED',
            _key_line(lines, 'prefer_related_applications'),
        )
    if 'id' not in data:
        yield 'MANIFEST-NO-ID', 0
    start_url, scope = data.get('start_url'), data.get('scope')
    if (
        isinstance(start_url, str)
        and isinstance(scope, str)
        and not _within_scope(start_url, scope)
    ):
        yield 'MANIFEST-START-OUTSIDE-SCOPE', _key_line(lines, 'start_url')


def _html_hits(lines: Sequence[str], text: str) -> Iterator[tuple[str, int]]:
    link = _first(lines, MANIFEST_LINK)
    if link is not None and 'apple-touch-icon' not in text:
        yield 'NO-APPLE-TOUCH-ICON', link


@dataclass
class CrossFile:
    """Facts gathered across files for rules that need more than one."""

    service_worker: bool = False
    sw_allowed: bool = False
    persist: bool = False
    ios_install: bool = False
    idb: list[tuple[str, int, str]] = field(default_factory=list)
    prompts: list[tuple[str, int, str]] = field(default_factory=list)

    def read(self, path: str, kind: str, lines: Sequence[str]) -> None:
        text = '\n'.join(lines)
        if kind == CONFIG:
            self.sw_allowed |= bool(SW_ALLOWED.search(text))
            return
        if kind not in {JS, HTML}:
            return
        self.sw_allowed |= any(
            SW_ALLOWED.search(line)
            and SETS_HEADER.search(line)
            and not COMMENT_LINE.search(line)
            for line in lines
        )
        self.service_worker |= kind == JS and bool(SW_MARKER.search(text))
        self.persist |= bool(PERSIST_CALL.search(text))
        self.ios_install |= bool(IOS_INSTALL_MARKER.search(text))
        buckets = [(BIP_MARKER, self.prompts)]
        if not TEST_PATH.search(path):
            buckets.append((IDB_MARKER, self.idb))
        for marker, bucket in buckets:
            i = _first(lines, marker)
            if i is not None and SUPPRESS not in lines[i]:
                bucket.append((path, i + 1, lines[i]))

    def findings(self) -> Iterator[Finding]:
        if self.service_worker and not self.persist:
            for path, line, text in self.idb:
                yield _finding('STORAGE-NO-PERSIST', path, line, text)
        if not self.ios_install:
            for path, line, text in self.prompts:
                yield _finding('INSTALL-PROMPT-ONLY', path, line, text)

    def keep(self, finding: Finding) -> bool:
        return not (finding.rule == 'SW-SCOPE-BROADER' and self.sw_allowed)


def _line_findings(path: str, kind: str, lines: list[str]) -> list[Finding]:
    text = '\n'.join(lines)
    hits: Iterable[tuple[str, int]]
    if kind == JS:
        hits = list(_js_hits(lines)) + list(_header_hits(lines))
        if SW_MARKER.search(text):
            hits += list(_sw_hits(lines, text))
    elif kind == CONFIG:
        hits = _header_hits(lines)
    elif kind == MANIFEST:
        hits = _manifest_hits(
            lines,
            text,
            by_extension=path.endswith('.webmanifest'),
        )
    else:
        hits = _html_hits(lines, text)
    found = []
    for rule_id, index in hits:
        source = lines[index] if index < len(lines) else ''
        if SUPPRESS in source:
            continue
        found.append(_finding(rule_id, path, index + 1, source))
    return found


def _sorted(findings: Iterable[Finding]) -> list[Finding]:
    unique = {(f.rule, f.path, f.line): f for f in findings}
    return sorted(unique.values(), key=lambda f: (f.path, f.line, f.rule))


def scan_text(filename: str, text: str) -> list[Finding]:
    """Every rule over one file's contents, as if it were the whole repo."""
    kind = file_kind(Path(filename))
    if kind is None:
        return []
    cross = CrossFile()
    found = _scan_one(cross, filename, kind, text)
    return _finish(cross, found)


def _scan_one(
    cross: CrossFile,
    path: str,
    kind: str,
    text: str,
) -> list[Finding]:
    lines = text.splitlines()
    cross.read(path, kind, lines)
    return _line_findings(path, kind, lines)


def _finish(cross: CrossFile, found: Iterable[Finding]) -> list[Finding]:
    kept = [f for f in found if cross.keep(f)]
    return _sorted([*kept, *cross.findings()])


def _git_files(root: Path) -> list[Path] | None:
    """Tracked plus untracked-but-not-ignored files, if root is in git."""
    try:
        result = subprocess.run(
            ['git', 'ls-files', '-co', '--exclude-standard', '-z'],
            cwd=root,
            capture_output=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    names = result.stdout.decode(errors='replace').split('\0')
    return [root / name for name in names if name]


def _walk(root: Path) -> Iterator[Path]:
    listed = _git_files(root)
    candidates = listed or root.rglob('*')
    for path in candidates:
        relative = path.relative_to(root).parts
        if any(part in SKIPPED_DIRECTORIES for part in relative[:-1]):
            continue
        if path.is_file() and file_kind(path) is not None:
            yield path


def _read(path: Path) -> str | None:
    try:
        if path.stat().st_size > MAX_FILE_BYTES:
            return None
        return path.read_text(errors='replace')
    except OSError:
        return None


def scan_paths(paths: Sequence[Path]) -> Report:
    """Scan files and directories; cross-file rules see all of them."""
    report = Report()
    seen: set[Path] = set()
    cross = CrossFile()
    found: list[Finding] = []
    for target in paths:
        if not target.exists():
            msg = f'no such path: {target}'
            raise PwaReviewError(msg)
        files = _walk(target) if target.is_dir() else iter([target])
        for path in files:
            resolved = path.resolve()
            kind = file_kind(path)
            if resolved in seen or kind is None:
                continue
            seen.add(resolved)
            text = _read(path)
            if text is None:
                continue
            report.files_scanned += 1
            found.extend(_scan_one(cross, str(path), kind, text))
    report.findings = _finish(cross, found)
    return report


def _severity_rank(severity: str) -> int:
    return SEVERITIES.index(severity)


def filter_report(report: Report, min_severity: str) -> Report:
    """Drop findings below a severity floor."""
    floor = _severity_rank(min_severity)
    return Report(
        findings=[
            f for f in report.findings if _severity_rank(f.severity) <= floor
        ],
        files_scanned=report.files_scanned,
    )


def render(report: Report) -> str:
    """Human-readable report, grouped by area."""
    lines: list[str] = []
    for area, reference in AREAS.items():
        found = sorted(
            (f for f in report.findings if f.area == area),
            key=lambda f: (_severity_rank(f.severity), f.path, f.line),
        )
        if not found:
            continue
        lines.append(f'{area} -- see {reference}')
        for finding in found:
            lines.append(
                f'  {finding.severity.upper():<6} '
                f'{finding.path}:{finding.line}  {finding.rule}  '
                f'{finding.message}',
            )
            if finding.snippet:
                lines.append(f'         > {finding.snippet}')
            lines.append(f'         fix: {finding.fix}')
            lines.append(f'         ref: {finding.ref}')
        lines.append('')
    counts = dict.fromkeys(SEVERITIES, 0)
    for finding in report.findings:
        counts[finding.severity] += 1
    lines.append(
        f'{len(report.findings)} finding(s) '
        f'({counts["high"]} high, {counts["medium"]} medium, '
        f'{counts["low"]} low) in {report.files_scanned} file(s) scanned. '
        'These are leads: confirm each by reading the code around it.',
    )
    return '\n'.join(lines) + '\n'


def as_json(report: Report) -> str:
    """The same report, machine-readable."""
    return json.dumps(
        {
            'findings': [asdict(f) for f in report.findings],
            'files_scanned': report.files_scanned,
        },
        indent=2,
    )


def version() -> str:
    """This checkout's plugin version, or `unknown` outside one."""
    manifest = (
        Path(__file__).resolve().parents[3] / '.claude-plugin' / 'plugin.json'
    )
    try:
        return str(json.loads(manifest.read_text())['version'])
    except (OSError, ValueError, KeyError):
        return 'unknown'


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. 0 nothing found, 1 findings, 2 nothing to scan."""
    parser = argparse.ArgumentParser(
        prog='pwa-review',
        description=(
            'Greppable Progressive Web App checks over service workers, '
            'registration code, web app manifests, HTML heads and the hosting '
            'config that serves sw.js. Hits are leads with an area, '
            'file:line, fix and primary-source link; the pwa-review playbook '
            'does the reading.'
        ),
        epilog=(
            'Diff only: git diff --name-only --diff-filter=d main... | '
            'xargs -r pwa-review   (scan the directory for the cross-file '
            'rules: persist(), Service-Worker-Allowed, iOS install path)'
        ),
    )
    parser.add_argument(
        '--version',
        action='version',
        version=f'pwa-review {version()}',
    )
    parser.add_argument(
        'paths',
        nargs='*',
        type=Path,
        default=[Path()],
        help='files or directories (default: cwd; directories honour '
        '.gitignore)',
    )
    parser.add_argument(
        '--json',
        action='store_true',
        dest='as_json',
        help='machine-readable output',
    )
    parser.add_argument(
        '--min-severity',
        choices=SEVERITIES,
        default='low',
        help='hide findings below this severity (default: low, show all)',
    )
    args = parser.parse_args(argv)

    try:
        report = filter_report(scan_paths(args.paths), args.min_severity)
    except PwaReviewError as error:
        print(f'pwa-review: {error}', file=sys.stderr)
        return EXIT_UNUSABLE

    print(as_json(report) if args.as_json else render(report), end='')
    if report.files_scanned == 0:
        print(
            'pwa-review: nothing scannable (no JS/TS, .webmanifest, HTML or '
            'hosting config) under the given paths',
            file=sys.stderr,
        )
        return EXIT_UNUSABLE
    return EXIT_FINDINGS if report.findings else EXIT_OK


if __name__ == '__main__':
    sys.exit(main())
