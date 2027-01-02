#!/usr/bin/env python3
"""Measure one page, or a before and an after, on a slowed-down phone."""

import argparse
import json
import os
import re
import signal
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))

import web_perf_chrome as chrome_runs
import web_perf_math as math
from web_perf_chrome import Action, CannotMeasureError, Chrome, Setup

Json = dict[str, Any]

EXIT_USAGE = 2
EXIT_CANNOT_MEASURE = 3
EXIT_STOPPED = 143
MOST_RUNS = 25
ROWS = (
    ('lcp', 'Biggest thing drawn (LCP)', 'ms'),
    ('lcp_first_byte', '  first byte', 'ms'),
    ('lcp_waiting', '  wait to start its download', 'ms'),
    ('lcp_loading', '  its download', 'ms'),
    ('lcp_drawing', '  wait to be drawn', 'ms'),
    ('fcp', 'First thing drawn (FCP)', 'ms'),
    ('tbt', 'Blocked while loading (TBT)', 'ms'),
    ('freeze_loading', 'Longest freeze, loading', 'ms'),
    ('cls', 'Layout shift (CLS)', ''),
    ('interaction', 'Slowest tap or key', 'ms'),
    ('interaction_waiting', '  wait to start', 'ms'),
    ('interaction_running', '  running handlers', 'ms'),
    ('interaction_drawing', '  drawing', 'ms'),
    ('freeze_using', 'Longest freeze, in use', 'ms'),
    ('script_kb', 'Script, sent', 'KB'),
    ('all_kb', 'All files, sent', 'KB'),
)
ONLY_WITH_ACTION = ('interaction', 'freeze_using')
TEXT_TYPES = ('Document', 'Script', 'Stylesheet', 'Fetch', 'XHR')
WORTH_COMPRESSING = 10_000

EPILOG = """\
examples:
  skill-tree web-perf-review http://localhost:4173/
  skill-tree web-perf-review http://localhost:4173/ --why --click '#save'
  skill-tree web-perf-review http://localhost:4173/ http://localhost:4174/

Give two addresses to compare a before and an after. Their runs take turns.
A change counts only if the slowest run of one side beats the fastest of the
other. Chrome comes from $CHROME_PATH, or the usual places.

exit: 0 measured; 2 bad use; 3 could not measure.
"""


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog='web-perf-review',
        description=__doc__,
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument('before', metavar='URL', help='the page')
    p.add_argument(
        'after',
        metavar='URL_AFTER',
        nargs='?',
        help='the same page after the change',
    )
    p.add_argument('--runs', type=int, default=5, help='per page (default 5)')
    p.add_argument(
        '--cpu',
        type=float,
        default=4,
        help='times slower than this computer (default 4)',
    )
    p.add_argument(
        '--fast-network',
        action='store_true',
        help='no slow 4G: for freezes, where the download is not the point',
    )
    p.add_argument(
        '--desktop',
        action='store_true',
        help='a desktop screen; add --cpu 1 for a desktop processor',
    )
    act = p.add_mutually_exclusive_group()
    act.add_argument('--click', metavar='CSS', help='then click this')
    act.add_argument(
        '--type',
        nargs=2,
        metavar=('CSS', 'TEXT'),
        help='then type into this',
    )
    p.add_argument(
        '--why',
        action='store_true',
        help='two extra runs on the last page: the longest freezes by'
        ' function, and unused code',
    )
    p.add_argument('--json', action='store_true', help='every run, as JSON')
    p.add_argument(
        '--my-site',
        action='store_true',
        help='allow a page that is not on this computer: only one you own',
    )
    p.add_argument(
        '--no-sandbox',
        action='store_true',
        help="turn Chrome's sandbox off, for pages you trust",
    )
    p.add_argument(
        '-V',
        '--version',
        action='version',
        version=f'web-perf-review {version()}',
    )
    return p


def version() -> str:
    root = Path(__file__).resolve().parents[3]
    try:
        manifest = (root / '.claude-plugin' / 'plugin.json').read_text()
        return str(json.loads(manifest)['version'])
    except (OSError, ValueError, KeyError):
        return 'unknown'


def check(p: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    for url in filter(None, (args.before, args.after)):
        if urlsplit(url).scheme not in ('http', 'https'):
            p.error(f'not a web address: {url}')
        if not (args.my_site or math.is_local(url)):
            p.error(
                f'{url} is not on this computer. Measure a local build, or'
                ' add --my-site if you own the site',
            )
    if not 1 <= args.runs <= MOST_RUNS:
        p.error(f'--runs must be 1 to {MOST_RUNS}')
    if args.cpu < 1:
        p.error('--cpu must be 1 or more')


def setup_from(args: argparse.Namespace) -> Setup:
    action = None
    if args.click:
        action = Action(args.click)
    elif args.type:
        action = Action(*args.type)
    return Setup(
        cpu=args.cpu,
        slow_network=not args.fast_network,
        desktop=args.desktop,
        action=action,
    )


def measure(
    chrome: Chrome,
    urls: list[str],
    setup: Setup,
    runs: int,
) -> list[list[Json]]:
    """A warm-up each, then turns in the order A B, B A, A B."""
    loads: list[list[Json]] = [[] for _ in urls]
    for url in urls:
        chrome_runs.load(chrome, url, setup)
    for turn in range(runs):
        order = list(enumerate(urls))
        for index, url in order if turn % 2 == 0 else reversed(order):
            loads[index].append(chrome_runs.load(chrome, url, setup))
            done = sum(map(len, loads))
            print(f'run {done} of {runs * len(urls)}', file=sys.stderr)
    return loads


def numbers(load: Json) -> dict[str, float | None]:
    scripts = [f['sent'] for f in load['files'] if f['type'] == 'Script']
    return {
        **math.metrics(load),
        'script_kb': sum(scripts) / 1000,
        'all_kb': sum(f['sent'] for f in load['files']) / 1000,
    }


def compare(sides: list[list[Json]]) -> list[Json]:
    tables = [[numbers(load) for load in loads] for loads in sides]
    rows = []
    for key, label, unit in ROWS:
        columns = [
            [value for run in runs if (value := run[key]) is not None]
            for runs in tables
        ]
        if not any(columns):
            continue
        row = {
            'key': key,
            'label': label,
            'unit': unit,
            'runs': columns,
            'sides': [math.summary(c) if c else None for c in columns],
        }
        if len(columns) > 1 and all(columns):
            row['verdict'] = math.verdict(*columns)
        rows.append(row)
    return rows


def show(value: Json | None, unit: str) -> str:
    if value is None:
        return 'none seen'
    places = 2 if unit == '' else 0
    low, mid, high = (
        f'{value[k]:.{places}f}' for k in ('low', 'median', 'high')
    )
    space = ' ' if unit else ''
    return f'{mid}{space}{unit} ({low}-{high})'


def table(rows: list[Json], *, acted: bool) -> list[str]:
    lines = []
    for row in rows:
        if not acted and row['key'].startswith(ONLY_WITH_ACTION):
            continue
        cells = [f'{show(side, row["unit"]):<26}' for side in row['sides']]
        verdict = row.get('verdict', '')
        if verdict == 'faster' and row['unit'] != 'ms':
            verdict = 'smaller'
        if verdict == 'slower' and row['unit'] != 'ms':
            verdict = 'bigger'
        line = f'{row["label"]:<30}{"".join(cells)}{verdict}'
        lines.append(line.rstrip())
    return lines


def page_facts(loads: list[Json]) -> list[str]:
    last = loads[-1]
    lines = [f'{last["elements"]} elements on the page']
    biggest = {
        f'{load["lcp"]["element"]} {short(load["lcp"]["url"])}'.strip()
        for load in loads
        if load['lcp']
    }
    lines += [f'LCP element: {name}' for name in sorted(biggest)]
    if last['shifts']:
        worst = max(last['shifts'], key=lambda s: s['value'])
        lines.append(
            f'biggest shift: {worst["value"]:.2f} at {worst["time"]:.0f} ms,'
            f' moved {", ".join(worst["moved"])}',
        )
    blocking = [short(r['url']) for r in last['resources'] if r['blocking']]
    if blocking:
        lines.append(f'holds back the first paint: {", ".join(blocking)}')
    lines += file_facts(last['files'])
    return lines


def file_facts(files: list[Json]) -> list[str]:
    lines = ['biggest files:']
    for file in sorted(files, key=lambda f: -f['sent'])[:5]:
        plain = (
            file['type'] in TEXT_TYPES
            and not file['encoding']
            and file['size'] > WORTH_COMPRESSING
        )
        packed = 'NOT COMPRESSED' if plain else file['encoding'] or 'as is'
        lines.append(
            f'  {file["sent"] / 1000:.0f} KB sent,'
            f' {file["size"] / 1000:.0f} KB unpacked, {packed},'
            f' cache: {file["cache"] or "no header"}  {short(file["url"])}',
        )
    return lines


def short(url: str) -> str:
    if url.startswith('data:'):
        return 'data: address'
    parts = urlsplit(url)
    path = parts.path or '/'
    return path if math.is_local(url) else f'{parts.netloc}{path}'


def busy_computer() -> list[str]:
    """Other work on the processor is the usual cause of wide spreads."""
    load, cores = os.getloadavg()[0], os.cpu_count() or 1
    if load <= cores / 2:
        return []
    note = (
        f'this computer is busy (load {load:.0f} on {cores} cores), so the'
        ' numbers are less steady. Close other work and run again'
    )
    return [note]


def warnings(sides: list[list[Json]], *, runs: int) -> list[str]:
    loads = [load for side in sides for load in side]
    urls = {file['url'] for load in loads for file in load['files']}
    found = []
    if math.looks_like_dev(urls):
        found.append(
            'this looks like a dev server. Measure a production build',
        )
    if not all(load['settled'] for load in loads):
        found.append(
            'the page never went quiet, so late work may be missing',
        )
    if runs < math.MIN_RUNS_FOR_VERDICT:
        found.append(
            f'fewer than {math.MIN_RUNS_FOR_VERDICT} runs: too few to'
            ' tell a change from noise',
        )
    return found


def find_causes(chrome: Chrome, url: str, setup: Setup) -> Json:
    trace, profile, acted = chrome_runs.load_with_trace(chrome, url, setup)
    tasks = math.long_tasks(trace, acted)
    for task in tasks:
        window = (task.pop('from_us'), task.pop('to_us'))
        task['functions'] = math.functions(profile, *window)
    coverage = chrome_runs.load_with_coverage(chrome, url, setup)
    return {'tasks': tasks, 'unused': math.unused_code(coverage)}


def causes(why: Json) -> list[str]:
    lines: list[str] = [
        '',
        'WHY (separate runs; the recorder makes them slower)',
    ]
    if not why['tasks']:
        lines.append('no task over 50 ms')
    for task in why['tasks']:
        work = ', '.join(f'{k} {ms}' for k, ms in task['work'].items())
        when = 'in use' if task.get('in_use') else 'loading'
        lines.append(
            f'{task["duration"]} ms freeze, {when},'
            f' at {task["start"]} ms: {work}',
        )
        lines += [
            f'  layout forced by script: {site["ms"]} ms in {site["times"]}'
            f' goes, {site["name"]} {place(site["where"])}'
            for site in task['forced'][:3]
        ]
        lines += functions(task['functions'])
    unused = [s for s in why['unused'] if s['unused'] > WORTH_COMPRESSING][:5]
    if unused:
        lines.append('script not run in this visit (before compression):')
    lines += [
        f'  {s["unused"] / 1000:.0f} of {s["size"] / 1000:.0f} KB'
        f'  {short(s["url"])}'
        for s in unused
    ]
    return lines


def functions(found: list[Json]) -> list[str]:
    def line(f: Json) -> str:
        return (
            f'    {f["own"]:.0f} own, {f["total"]:.0f} in all:'
            f' {f["name"]} {place(f["where"])}'
        )

    busy = [f for f in found if f['total'] >= 1]
    by_own = busy[:3]
    callers = [
        f for f in sorted(busy, key=lambda f: -f['total']) if f not in by_own
    ][:3]
    if not busy:
        return []
    return ['  functions, ms:', *map(line, by_own + callers)]


def place(where: str) -> str:
    """`short` for an address that ends in :line or :line:column."""
    found = re.fullmatch(r'(.*?)((?::\d+){1,2})', where)
    if not found:
        return short(where)
    return f'{short(found[1])}{found[2]}'


def heading(chrome: Chrome, setup: Setup, runs: int) -> str:
    screen = 'desktop' if setup.desktop else 'phone'
    network = 'slow 4G' if setup.slow_network else 'full-speed network'
    return (
        f'{runs} runs each, {screen} screen, processor {setup.cpu:g}x slower,'
        f' {network}, {chrome.version}. Median (lowest-highest).\n'
        'Lab numbers from this computer, not from real users.'
    )


def report(
    chrome: Chrome,
    args: argparse.Namespace,
    sides: list[list[Json]],
    why: Json | None,
    busy: list[str],
) -> str:
    setup = setup_from(args)
    lines = [heading(chrome, setup, args.runs), '']
    notes = busy + warnings(sides, runs=args.runs)
    lines += [f'WARNING: {note}' for note in notes]
    if len(sides) > 1:
        lines.append(f'{"":<30}{"before":<26}{"after":<26}')
    acted = setup.action is not None
    lines += table(compare(sides), acted=acted)
    lines += ['', *page_facts(sides[-1])]
    if why is not None:
        lines += causes(why)
    return '\n'.join(lines)


def main(argv: list[str]) -> int:
    p = parser()
    if not argv:
        p.print_help()
        return EXIT_USAGE
    args = p.parse_args(argv)
    check(p, args)
    # A caller's time limit must not leave a Chrome and its folder behind.
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(EXIT_STOPPED))
    setup = setup_from(args)
    urls = [url for url in (args.before, args.after) if url]
    busy = busy_computer()
    try:
        path = chrome_runs.find_chrome()
        with Chrome(path, sandbox=not args.no_sandbox) as chrome:
            sides = measure(chrome, urls, setup, args.runs)
            why = find_causes(chrome, urls[-1], setup) if args.why else None
            if args.json:
                print(as_json(chrome, sides, why, busy))
            else:
                print(report(chrome, args, sides, why, busy))
    except CannotMeasureError as error:
        print(f'web-perf-review: {error}', file=sys.stderr)
        return EXIT_CANNOT_MEASURE
    return 0


def as_json(
    chrome: Chrome,
    sides: list[list[Json]],
    why: Json | None,
    busy: list[str],
) -> str:
    return json.dumps(
        {
            'chrome': chrome.version,
            'rows': compare(sides),
            'warnings': busy + warnings(sides, runs=len(sides[0])),
            'loads': sides,
            'why': why,
        },
        indent=2,
    )


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
