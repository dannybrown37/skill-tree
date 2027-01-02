#!/usr/bin/env python3
"""Loads a page in a fresh, slowed-down Chrome and records what happened.

Talks to Chrome over a pipe, so there is no open port and nothing to install.
"""

import contextlib
import fcntl
import json
import os
import select
import shutil
import subprocess
import tempfile
import time
from collections.abc import Callable, Generator, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Self

Json = dict[str, Any]

# Lighthouse's phone and its live "Slow 4G" and 4x CPU settings:
# https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md
PHONE = {
    'width': 412,
    'height': 823,
    'deviceScaleFactor': 1.75,
    'mobile': True,
}
DESKTOP = {
    'width': 1350,
    'height': 940,
    'deviceScaleFactor': 1,
    'mobile': False,
}
SLOW_4G = {
    'offline': False,
    'latency': 562.5,
    'downloadThroughput': 1474.56 * 1024 / 8,
    'uploadThroughput': 675 * 1024 / 8,
}
QUIET_MS = 1000
LOAD_LIMIT_S = 90
SETTLE_LIMIT_S = 20
CALL_LIMIT_S = 60

BINARIES = (
    # Same engine, made for this, and it starts in more sandboxes.
    'chrome-headless-shell',
    'google-chrome',
    'google-chrome-stable',
    'chromium',
    'chromium-browser',
    'chrome',
    'msedge',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
)
TRACE_CATEGORIES = [
    '-*',
    'devtools.timeline',
    'disabled-by-default-devtools.timeline',
    'disabled-by-default-devtools.timeline.stack',
    'blink.user_timing',
    'v8',
]

WATCH = """
(() => {
  const seen = window.__webPerf =
    {lcp: null, shifts: [], tasks: [], events: []};
  const label = (node) => {
    if (!node) return '(removed)';
    if (node.nodeType !== 1) node = node.parentElement;
    if (!node) return '(removed)';
    const id = node.id ? '#' + node.id : '';
    const names = [...node.classList].slice(0, 2).map((c) => '.' + c);
    return node.localName + id + names.join('');
  };
  const on = (type, save, more = {}) => new PerformanceObserver(
    (list) => list.getEntries().forEach(save)
  ).observe({type, buffered: true, ...more});
  on('largest-contentful-paint', (e) => {
    seen.lcp = {time: e.startTime, url: e.url, element: label(e.element)};
  });
  on('layout-shift', (e) => {
    if (e.hadRecentInput) return;
    seen.shifts.push({time: e.startTime, value: e.value,
      moved: e.sources.slice(0, 3).map((s) => label(s.node))});
  });
  on('longtask', (e) => {
    seen.tasks.push({start: e.startTime, duration: e.duration});
  });
  on('event', (e) => {
    if (e.interactionId) seen.events.push({id: e.interactionId,
      start: e.startTime, run: e.processingStart, done: e.processingEnd,
      duration: e.duration});
  }, {durationThreshold: 16});
})()
"""
READ = """
(() => {
  const nav = performance.getEntriesByType('navigation')[0];
  const fcp = performance.getEntriesByName('first-contentful-paint')[0];
  const seen = window.__webPerf;
  const resources = performance.getEntriesByType('resource').map((r) => ({
    url: r.name, start: r.requestStart || r.startTime, end: r.responseEnd,
    blocking: r.renderBlockingStatus === 'blocking'}));
  return {...seen, resources, origin: performance.timeOrigin,
    ttfb: nav.responseStart, loaded: nav.loadEventEnd,
    fcp: fcp ? fcp.startTime : null,
    elements: document.querySelectorAll('*').length};
})()
"""
FIND = """
((selector) => {
  const node = document.querySelector(selector);
  if (!node) return null;
  node.scrollIntoView({block: 'center', behavior: 'instant'});
  const box = node.getBoundingClientRect();
  const x = box.x + box.width / 2, y = box.y + box.height / 2;
  const top = document.elementFromPoint(x, y);
  const hit = !!top && (node.contains(top) || top.contains(node));
  return {x, y, hit};
})(%s)
"""
FOCUS = """
((selector) => {
  const node = document.querySelector(selector);
  node.focus();
  return document.activeElement === node && !node.readOnly
    && (node.matches('input, textarea') || node.isContentEditable);
})(%s)
"""
NEXT_FRAME = (
    'new Promise((done) => requestAnimationFrame(() => setTimeout(done)))'
)


class CannotMeasureError(Exception):
    """The run gave no number worth showing."""


@dataclass(frozen=True)
class Action:
    """What to do to the page once it has loaded."""

    selector: str
    text: str | None = None


@dataclass(frozen=True)
class Setup:
    """Held the same for every run in a comparison."""

    cpu: float = 4
    slow_network: bool = True
    desktop: bool = False
    action: Action | None = None


def find_chrome() -> str:
    given = os.environ.get('CHROME_PATH')
    for name in BINARIES if given is None else (given,):
        path = shutil.which(name)
        if path is not None:
            return path
    playwright = Path.home() / '.cache' / 'ms-playwright'
    found = [
        *playwright.glob('chromium_headless_shell-*/*/*headless*shell'),
        *playwright.glob('chromium-*/chrome-linux*/chrome'),
    ]
    if found:
        return str(found[0])
    msg = 'no Chrome found. Set CHROME_PATH to a Chrome or Chromium program'
    raise CannotMeasureError(msg)


class Chrome:
    """One browser process. Each page gets its own empty profile."""

    def __init__(self, path: str, *, sandbox: bool = True) -> None:
        self._folder = tempfile.mkdtemp(prefix='web-perf-', dir=_scratch())
        command = [
            path,
            '--headless=new',
            '--remote-debugging-pipe',
            f'--user-data-dir={self._folder}',
            '--no-first-run',
            '--no-default-browser-check',
            '--disable-extensions',
            '--disable-component-update',
            '--disable-background-networking',
            '--disable-sync',
            '--mute-audio',
            *([] if sandbox else ['--no-sandbox']),
            'about:blank',
        ]
        self._calls = 0
        self._buffer = b''
        self._listeners: list[Callable[[Json], None]] = []
        self._process, self._in, self._out = _start(command, self._folder)
        try:
            self.version = self.call('Browser.getVersion')['product']
        except CannotMeasureError:
            self.close()
            raise

    def call(
        self,
        method: str,
        params: Json | None = None,
        session: str | None = None,
    ) -> Json:
        self._calls += 1
        wanted = self._calls
        message = {'id': wanted, 'method': method, 'params': params or {}}
        if session is not None:
            message['sessionId'] = session
        try:
            data = json.dumps(message).encode() + b'\0'
            while data:
                data = data[os.write(self._in, data) :]
        except BrokenPipeError:
            self._stopped()
        for reply in self._read(CALL_LIMIT_S):
            if reply.get('id') == wanted:
                if 'error' in reply:
                    msg = f'{method}: {reply["error"]["message"]}'
                    raise CannotMeasureError(msg)
                return reply['result']
        msg = f'Chrome did not answer {method} in {CALL_LIMIT_S} s'
        raise CannotMeasureError(msg)

    def wait(self, seconds: float) -> None:
        for _ in self._read(seconds):
            pass

    @contextlib.contextmanager
    def listening(self, listener: Callable[[Json], None]) -> Generator[None]:
        self._listeners.append(listener)
        try:
            yield
        finally:
            self._listeners.remove(listener)

    def _read(self, seconds: float) -> Iterator[Json]:
        until = time.monotonic() + seconds
        while True:
            while b'\0' in self._buffer:
                raw, self._buffer = self._buffer.split(b'\0', 1)
                message = json.loads(raw)
                if 'method' in message:
                    for listener in list(self._listeners):
                        listener(message)
                yield message
            left = until - time.monotonic()
            if left <= 0 or not select.select([self._out], [], [], left)[0]:
                return
            chunk = os.read(self._out, 1 << 20)
            if not chunk:
                self._stopped()
            self._buffer += chunk

    def _stopped(self) -> None:
        log = Path(self._folder, 'chrome.log').read_text(errors='replace')
        # Its crash reporter always writes last, and never the reason.
        said = [line for line in log.splitlines() if 'crashpad' not in line]
        last = said[-3:] or ['no message']
        msg = f'Chrome stopped: {" / ".join(last)[:600]}'
        if 'sandbox' in log.lower():
            msg += (
                "\nChrome's own sandbox can't start here. For a page you"
                ' trust, add --no-sandbox'
            )
        if 'process_singleton' in log:
            msg += (
                '\nThis sandbox blocks a socket that full Chrome needs. Set'
                ' CHROME_PATH to a chrome-headless-shell, which does not'
            )
        raise CannotMeasureError(msg)

    def close(self) -> None:
        # Asked to close, Chrome waits for its helpers. Killed, it leaves
        # them writing to the folder while it is being deleted.
        with contextlib.suppress(CannotMeasureError, OSError):
            self.call('Browser.close')
        try:
            self._process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self._process.kill()
            self._process.wait()
        for fd in (self._in, self._out):
            os.close(fd)
        for _ in range(20):
            shutil.rmtree(self._folder, ignore_errors=True)
            time.sleep(0.1)
            if not Path(self._folder).exists():
                break

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()


def _scratch() -> str | None:
    """In an agent's sandbox $TMPDIR is often read-only and /tmp is not."""
    for folder in (tempfile.gettempdir(), '/tmp'):  # noqa: S108
        if os.access(folder, os.W_OK):
            return folder
    return None


def _start(
    command: list[str],
    folder: str,
) -> tuple[subprocess.Popen[bytes], int, int]:
    """Chrome reads commands on descriptor 3 and answers on 4."""
    chrome_reads, we_write = os.pipe()
    we_read, chrome_writes = os.pipe()
    high = [
        fcntl.fcntl(fd, fcntl.F_DUPFD_CLOEXEC, 10)
        for fd in (chrome_reads, chrome_writes)
    ]
    os.close(chrome_reads)
    os.close(chrome_writes)

    def wire() -> None:
        os.dup2(high[0], 3)
        os.dup2(high[1], 4)

    with Path(folder, 'chrome.log').open('wb') as log:
        process = subprocess.Popen(
            command,
            stdin=subprocess.DEVNULL,
            stdout=log,
            stderr=log,
            close_fds=False,
            preexec_fn=wire,  # noqa: PLW1509
            env={
                **os.environ,
                'HOME': folder,
                'XDG_DATA_HOME': folder,
                'XDG_CONFIG_HOME': folder,
                'XDG_CACHE_HOME': folder,
                'TMPDIR': str(Path(folder).parent),
            },
        )
    for fd in high:
        os.close(fd)
    return process, we_write, we_read


class Page:
    """One cold load: empty cache, no cookies, nothing from earlier runs."""

    def __init__(self, chrome: Chrome, setup: Setup) -> None:
        self._chrome = chrome
        self._setup = setup
        self._context = chrome.call('Target.createBrowserContext')[
            'browserContextId'
        ]
        target = chrome.call(
            'Target.createTarget',
            {'url': 'about:blank', 'browserContextId': self._context},
        )['targetId']
        self._session = chrome.call(
            'Target.attachToTarget',
            {'targetId': target, 'flatten': True},
        )['sessionId']
        self._waiting: set[str] = set()
        self.files: dict[str, Json] = {}
        self._status: int | None = None
        self._origin: float | None = None

    def call(self, method: str, params: Json | None = None) -> Json:
        return self._chrome.call(method, params, self._session)

    def evaluate(self, script: str) -> Any:  # noqa: ANN401
        reply = self.call(
            'Runtime.evaluate',
            {
                'expression': script,
                'returnByValue': True,
                'awaitPromise': True,
            },
        )
        if 'exceptionDetails' in reply:
            detail = reply['exceptionDetails']
            text = detail.get('exception', {}).get('description', '')
            msg = f'the page could not be read: {text or detail["text"]}'
            raise CannotMeasureError(msg)
        return reply['result'].get('value')

    def measure(self, url: str) -> Json:
        with self._chrome.listening(self._on_event):
            self._prepare()
            reply = self.call('Page.navigate', {'url': url})
            if 'errorText' in reply:
                msg = f'{url} did not open: {reply["errorText"]}'
                raise CannotMeasureError(msg)
            self._wait_for_load(url)
            settled = self._settle()
            acted = None
            if self._setup.action:
                acted = self.evaluate('performance.now()')
                self._act(self._setup.action)
                settled = self._settle() and settled
            seen = self._read_page()
        return {
            **seen,
            'acted': acted,
            'settled': settled,
            'files': list(self.files.values()),
        }

    def _prepare(self) -> None:
        for domain in ('Page', 'Runtime', 'Network'):
            self.call(f'{domain}.enable')
        screen = DESKTOP if self._setup.desktop else PHONE
        self.call('Emulation.setDeviceMetricsOverride', screen)
        self.call(
            'Emulation.setTouchEmulationEnabled',
            {'enabled': not self._setup.desktop},
        )
        if self._setup.slow_network:
            self.call('Network.emulateNetworkConditions', SLOW_4G)
        self.call(
            'Emulation.setCPUThrottlingRate',
            {'rate': self._setup.cpu},
        )
        self.call('Page.addScriptToEvaluateOnNewDocument', {'source': WATCH})

    def _on_event(self, message: Json) -> None:
        if message.get('sessionId') != self._session:
            return
        name, params = message['method'], message['params']
        request = params.get('requestId')
        if name == 'Network.requestWillBeSent':
            if not params['request']['url'].endswith('/favicon.ico'):
                self._waiting.add(request)
        elif name == 'Network.responseReceived':
            self._save_response(request, params)
        elif name == 'Network.dataReceived' and request in self.files:
            self.files[request]['size'] += params['dataLength']
        elif name in ('Network.loadingFinished', 'Network.loadingFailed'):
            self._waiting.discard(request)
            if request in self.files:
                sent = params.get('encodedDataLength', 0)
                self.files[request]['sent'] = sent

    def _save_response(self, request: str, params: Json) -> None:
        response = params['response']
        headers = {k.lower(): v for k, v in response['headers'].items()}
        if params['type'] == 'Document' and self._status is None:
            self._status = response['status']
        self.files[request] = {
            'url': response['url'],
            'type': params['type'],
            'status': response['status'],
            'sent': 0,
            'size': 0,
            'encoding': headers.get('content-encoding', ''),
            'cache': headers.get('cache-control', ''),
        }

    def _wait_for_load(self, url: str) -> None:
        until = time.monotonic() + LOAD_LIMIT_S
        script = 'document.readyState === "complete" && !!window.__webPerf'
        while not self.evaluate(script):
            if time.monotonic() > until:
                msg = f'{url} was still loading after {LOAD_LIMIT_S} s'
                raise CannotMeasureError(msg)
            self._chrome.wait(0.1)
        if (self._status or 0) >= 400:
            msg = f'{url} answered {self._status}: that is an error page'
            raise CannotMeasureError(msg)

    def _settle(self) -> bool:
        """Wait for a second with no requests and no long tasks."""
        until = time.monotonic() + SETTLE_LIMIT_S
        quiet_since = time.monotonic()
        tasks = -1
        while time.monotonic() < until:
            count = len(self._read_page()['tasks'])
            if self._waiting or count != tasks:
                quiet_since, tasks = time.monotonic(), count
            if (time.monotonic() - quiet_since) * 1000 >= QUIET_MS:
                return True
            self._chrome.wait(0.1)
        return False

    def _read_page(self) -> Json:
        seen: Json = self.evaluate(READ)
        if self._origin is None:
            self._origin = seen['origin']
        if seen['origin'] != self._origin:
            msg = 'the page went somewhere else during the run'
            raise CannotMeasureError(msg)
        return seen

    def _act(self, action: Action) -> None:
        selector = json.dumps(action.selector)
        spot = self.evaluate(FIND % selector)
        if spot is None:
            msg = f'nothing on the page matches {action.selector}'
            raise CannotMeasureError(msg)
        if action.text is not None:
            if not self.evaluate(FOCUS % selector):
                msg = f'{action.selector} does not take typing'
                raise CannotMeasureError(msg)
            for letter in action.text:
                self._press(letter)
            return
        if not spot['hit']:
            msg = f'{action.selector} is hidden or covered: a click misses it'
            raise CannotMeasureError(msg)
        for kind in ('mousePressed', 'mouseReleased'):
            self.call(
                'Input.dispatchMouseEvent',
                {
                    'type': kind,
                    'x': spot['x'],
                    'y': spot['y'],
                    'button': 'left',
                    'clickCount': 1,
                },
            )
        self.evaluate(NEXT_FRAME)

    def _press(self, letter: str) -> None:
        key: Json = {'key': letter}
        # Only these share their key code with their character code.
        if letter == ' ' or (letter.isascii() and letter.isalnum()):
            key['windowsVirtualKeyCode'] = ord(letter.upper())
        self.call(
            'Input.dispatchKeyEvent',
            {**key, 'type': 'keyDown', 'text': letter},
        )
        self.call('Input.dispatchKeyEvent', {**key, 'type': 'keyUp'})
        self.evaluate(NEXT_FRAME)

    def close(self) -> None:
        self._chrome.call(
            'Target.disposeBrowserContext',
            {'browserContextId': self._context},
        )


def load(chrome: Chrome, url: str, setup: Setup) -> Json:
    page = Page(chrome, setup)
    try:
        return page.measure(url)
    finally:
        page.close()


def load_with_trace(
    chrome: Chrome,
    url: str,
    setup: Setup,
) -> tuple[list[Json], Json, float | None]:
    """One slower run with the recorder on. Its times are not for the table."""
    trace: list[Json] = []
    done: list[bool] = []

    def collect(message: Json) -> None:
        if message['method'] == 'Tracing.dataCollected':
            trace.extend(message['params']['value'])
        elif message['method'] == 'Tracing.tracingComplete':
            done.append(True)

    page = Page(chrome, setup)
    try:
        with chrome.listening(collect):
            page.call('Profiler.enable')
            page.call('Profiler.setSamplingInterval', {'interval': 500})
            chrome.call(
                'Tracing.start',
                {
                    'traceConfig': {'includedCategories': TRACE_CATEGORIES},
                    'transferMode': 'ReportEvents',
                },
            )
            page.call('Profiler.start')
            seen = page.measure(url)
            profile = page.call('Profiler.stop')['profile']
            chrome.call('Tracing.end')
            until = time.monotonic() + CALL_LIMIT_S
            while not done and time.monotonic() < until:
                chrome.wait(0.1)
            if not done:
                msg = 'Chrome did not finish writing the trace'
                raise CannotMeasureError(msg)
    finally:
        page.close()
    return trace, profile, seen['acted']


def load_with_coverage(chrome: Chrome, url: str, setup: Setup) -> list[Json]:
    page = Page(chrome, setup)
    try:
        page.call('Profiler.enable')
        page.call(
            'Profiler.startPreciseCoverage',
            {'callCount': False, 'detailed': True},
        )
        page.measure(url)
        return page.call('Profiler.takePreciseCoverage')['result']
    finally:
        page.close()
