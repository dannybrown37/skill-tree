"""The CLI around the runs, and a few runs in real Chrome."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, Self

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import web_perf_chrome as chrome_runs
import web_perf_review_cli as cli

WRAPPER = Path(__file__).parent / 'web-perf-review'
LOCAL = 'http://localhost:1/'

PAGES = {
    '/': '<!doctype html><link rel=stylesheet href=/a.css>'
    '<h1>Plants</h1><button id=go>Go</button><a id=away href=/other>Other</a>'
    '<div id=box><input></div><ul></ul><script src=/app.js></script>',
    '/other': '<h1>Other</h1>',
    '/a.css': 'h1 { color: green }',
    '/app.js': """
function busy(ms) { const t = performance.now();
  while (performance.now() - t < ms); }
function unused() { return 1 }
const list = document.querySelector('ul');
for (let i = 0; i < 300; i++) list.append(document.createElement('li'));
document.querySelector('#go').onclick = function onGo() {
  busy(200);
  for (const row of [...list.children].slice(0, 50)) {
    row.style.paddingTop = '2px'; row.offsetHeight; }
};
""",
}


class Handler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        body = PAGES.get(self.path, '<p>Gone').encode()
        self.send_response(200 if self.path in PAGES else 404)
        kinds = {'.js': 'text/javascript', '.css': 'text/css'}
        kind = kinds.get(Path(self.path).suffix, 'text/html')
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_: object) -> None:
        pass


@pytest.fixture
def site(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    monkeypatch.setattr(chrome_runs, 'QUIET_MS', 200)
    server = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f'http://127.0.0.1:{server.server_port}'
    server.shutdown()


def has_chrome() -> bool:
    try:
        chrome_runs.find_chrome()
    except chrome_runs.CannotMeasureError:
        return False
    return True


needs_chrome = pytest.mark.skipif(not has_chrome(), reason='no Chrome here')


@pytest.mark.parametrize(
    ('args', 'says'),
    [
        (['https://example.com/'], '--my-site'),
        ([LOCAL, 'https://example.com/'], '--my-site'),
        (['file:///etc/hosts'], 'not a web address'),
        ([LOCAL, '--runs', '0'], '--runs must be'),
        ([LOCAL, '--cpu', '0.5'], '--cpu must be'),
        ([LOCAL, '--click', 'a', '--type', 'b', 'c'], 'not allowed with'),
    ],
)
def test_bad_use_never_starts_chrome(
    args: list[str],
    says: str,
    capsys: pytest.CaptureFixture[str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(cli, 'Chrome', None)
    with pytest.raises(SystemExit) as stop:
        cli.main(args)
    assert stop.value.code == cli.EXIT_USAGE
    assert says in capsys.readouterr().err


def test_version_and_bare_run_need_no_chrome() -> None:
    def run(*args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run(
            [str(WRAPPER), *args],
            capture_output=True,
            text=True,
            check=False,
            env={'PATH': '/usr/bin:/bin', 'CHROME_PATH': '/nope'},
        )

    shown = run('--version')
    assert shown.returncode == 0
    assert shown.stdout.startswith('web-perf-review ')
    bare = run()
    assert bare.returncode == cli.EXIT_USAGE
    assert 'examples:' in bare.stdout


def load(lcp: float = 1000, **changes: object) -> dict[str, Any]:
    return {
        'ttfb': 10,
        'fcp': 500,
        'lcp': {'time': lcp, 'url': '', 'element': 'h1'},
        'resources': [
            {'url': f'{LOCAL}a.css', 'start': 1, 'end': 2, 'blocking': True},
        ],
        'shifts': [{'time': 700, 'value': 0.3, 'moved': ['p.ad', 'h2']}],
        'tasks': [],
        'events': [],
        'elements': 12,
        'acted': None,
        'settled': True,
        'files': [
            {
                'url': f'{LOCAL}app.js',
                'type': 'Script',
                'status': 200,
                'sent': 50_000,
                'size': 50_000,
                'encoding': '',
                'cache': '',
            },
        ],
        **changes,
    }


class FakeChrome:
    version = 'Chrome/1'

    def __init__(self, *_: object, **__: object) -> None:
        pass

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        pass


@pytest.fixture
def order(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    visited: list[str] = []

    def fake(_: object, url: str, __: object) -> dict[str, Any]:
        visited.append(url[-1])
        return load(lcp=1000 if url.endswith('a') else 600)

    monkeypatch.setattr(cli, 'Chrome', FakeChrome)
    monkeypatch.setattr(chrome_runs, 'find_chrome', lambda: '')
    monkeypatch.setattr(chrome_runs, 'load', fake)
    return visited


def test_before_and_after_take_turns(
    order: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main([f'{LOCAL}a', f'{LOCAL}b']) == 0
    assert ''.join(order) == 'ab' + 'abbaabbaab'
    out = capsys.readouterr().out
    [lcp] = [line for line in out.splitlines() if '(LCP)' in line]
    assert '1000 ms (1000-1000)' in lcp
    assert lcp.endswith('faster')
    assert 'Slowest tap' not in out


@pytest.mark.usefixtures('order')
def test_the_report_names_what_to_look_at(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert cli.main([f'{LOCAL}a', '--runs', '2']) == 0
    out = capsys.readouterr().out
    for text in (
        'LCP element: h1',
        'biggest shift: 0.30 at 700 ms, moved p.ad, h2',
        'holds back the first paint: /a.css',
        'NOT COMPRESSED, cache: no header  /app.js',
        'WARNING: fewer than 5 runs',
        'not from real users',
    ):
        assert text in out


@pytest.mark.parametrize(
    ('where', 'shown'),
    [
        (f'{LOCAL}app.js?v=3:41', '/app.js:41'),
        (f'{LOCAL}app.js:1:200', '/app.js:1:200'),
        ('https://cdn.example.com/x.js:7', 'cdn.example.com/x.js:7'),
    ],
)
def test_a_place_keeps_its_line(where: str, shown: str) -> None:
    assert cli.place(where) == shown


@pytest.mark.parametrize(
    ('changes', 'says'),
    [
        ({'settled': False}, 'never went quiet'),
        (
            {'files': [{'url': f'{LOCAL}@vite/client'}]},
            'dev server',
        ),
    ],
)
def test_warnings(changes: dict[str, Any], says: str) -> None:
    [warning] = cli.warnings([[load(**changes)]], runs=5)
    assert says in warning


@pytest.mark.parametrize(('load', 'busy'), [(1.0, False), (6.0, True)])
def test_a_busy_computer_is_named(
    load: float,
    monkeypatch: pytest.MonkeyPatch,
    *,
    busy: bool,
) -> None:
    monkeypatch.setattr(cli.os, 'getloadavg', lambda: (load, 0, 0))
    monkeypatch.setattr(cli.os, 'cpu_count', lambda: 8)
    assert bool(cli.busy_computer()) is busy


def test_no_chrome_is_a_clear_message(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv('CHROME_PATH', '/nope/chrome')
    monkeypatch.setattr(Path, 'home', lambda: Path('/nope'))
    assert cli.main([LOCAL]) == cli.EXIT_CANNOT_MEASURE
    assert 'CHROME_PATH' in capsys.readouterr().err


def test_a_chrome_that_dies_is_reported(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv('CHROME_PATH', shutil.which('false') or '')
    assert cli.main([LOCAL]) == cli.EXIT_CANNOT_MEASURE
    assert 'Chrome stopped' in capsys.readouterr().err


@needs_chrome
def test_a_real_click_is_timed_and_explained(
    site: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = [f'{site}/', '--runs', '1', '--cpu', '1', '--fast-network']
    assert cli.main([*args, '--click', '#go', '--why', '--json']) == 0
    found = json.loads(capsys.readouterr().out)
    rows = {row['key']: row['sides'][0]['median'] for row in found['rows']}
    assert rows['interaction'] >= 200
    assert rows['interaction_running'] >= 190
    assert rows['freeze_using'] >= 190
    assert rows['lcp'] > 0
    loaded = found['loads'][0][0]
    assert [r['url'] for r in loaded['resources'] if r['blocking']] == [
        f'{site}/a.css',
        f'{site}/app.js',
    ]
    slowest = found['why']['tasks'][0]
    places = {f['name']: f['where'] for f in slowest['functions']}
    assert places['busy'] == f'{site}/app.js:2'
    assert slowest['forced'][0]['where'] == f'{site}/app.js:10'
    assert found['why']['unused'][0]['unused'] > 0


@pytest.fixture
def short_folder() -> Iterator[Path]:
    """Chrome dies on pytest's own long paths: its socket name won't fit."""
    with tempfile.TemporaryDirectory(dir='/tmp') as folder:
        yield Path(folder)


@needs_chrome
def test_being_stopped_leaves_nothing_behind(
    site: str,
    short_folder: Path,
) -> None:
    process = subprocess.Popen(
        [str(WRAPPER), f'{site}/', '--runs', '25'],
        env={**os.environ, 'TMPDIR': str(short_folder)},
        stderr=subprocess.PIPE,
        text=True,
    )
    assert process.stderr is not None
    assert process.stderr.readline().startswith('run 1')
    assert list(short_folder.glob('web-perf-*'))
    process.terminate()
    assert process.wait(timeout=30) == cli.EXIT_STOPPED
    assert not list(short_folder.glob('web-perf-*'))


@needs_chrome
def test_typed_text_arrives_as_typed(site: str) -> None:
    setup = chrome_runs.Setup(
        cpu=1,
        slow_network=False,
        action=chrome_runs.Action('#box input', "a.b-'ß("),
    )
    with chrome_runs.Chrome(chrome_runs.find_chrome()) as chrome:
        page = chrome_runs.Page(chrome, setup)
        page.measure(f'{site}/')
        typed = page.evaluate('document.querySelector("input").value')
    assert typed == "a.b-'ß("


@needs_chrome
@pytest.mark.parametrize(
    ('path', 'more', 'says'),
    [
        ('/missing', [], '404'),
        ('/', ['--click', '#nope'], 'nothing on the page matches'),
        ('/', ['--click', '#away'], 'went somewhere else'),
        ('/', ['--type', '#box', 'a'], 'does not take typing'),
    ],
)
def test_a_wrong_page_gives_no_numbers(
    site: str,
    path: str,
    more: list[str],
    says: str,
    capsys: pytest.CaptureFixture[str],
) -> None:
    args = [f'{site}{path}', '--runs', '1', '--cpu', '1', '--fast-network']
    assert cli.main([*args, *more]) == cli.EXIT_CANNOT_MEASURE
    captured = capsys.readouterr()
    assert says in captured.err
    assert captured.out == ''
