#!/usr/bin/env python3
"""Turns what Chrome recorded into numbers, causes and a verdict."""

import ipaddress
import statistics
from collections import defaultdict
from collections.abc import Iterable
from typing import Any
from urllib.parse import urlsplit

LCP_PARTS = ('lcp_first_byte', 'lcp_waiting', 'lcp_loading', 'lcp_drawing')
LONG_TASK_MS = 50
SHIFT_GAP_MS = 1000
SHIFT_BURST_MS = 5000
# Fully separate ranges come up by chance in 2 of 252 orderings at 5 v 5 runs,
# but in 1 of 10 at 3 v 3.
MIN_RUNS_FOR_VERDICT = 5
US_PER_MS = 1000

WORK = {
    'FunctionCall': 'script',
    'EvaluateScript': 'script',
    'EventDispatch': 'script',
    'TimerFire': 'script',
    'FireAnimationFrame': 'script',
    'RunMicrotasks': 'script',
    'v8.compile': 'script',
    'v8.compileModule': 'script',
    'v8.evaluateModule': 'script',
    'MajorGC': 'memory clean-up',
    'MinorGC': 'memory clean-up',
    'V8.GC_MARK_COMPACTOR': 'memory clean-up',
    'ParseHTML': 'parsing HTML',
    'UpdateLayoutTree': 'style',
    'Layout': 'layout',
    'PrePaint': 'paint',
    'Paint': 'paint',
    'Layerize': 'paint',
    'Commit': 'paint',
}
FORCED = ('Layout', 'UpdateLayoutTree')
DEV_MARKS = (
    '/@vite/client',
    '/@react-refresh',
    'webpack-hmr',
    '__webpack_hmr',
    'hot-update.js',
    '.development.js',
)

Json = dict[str, Any]


def verdict(before: list[float], after: list[float]) -> str:
    if set(before) == set(after) and len(set(before)) == 1:
        return 'same'
    if min(len(before), len(after)) < MIN_RUNS_FOR_VERDICT:
        return 'too few runs'
    if max(after) < min(before):
        return 'faster'
    if min(after) > max(before):
        return 'slower'
    return 'no clear change'


def summary(values: list[float]) -> Json:
    return {
        'median': statistics.median(values),
        'low': min(values),
        'high': max(values),
    }


def metrics(page: Json) -> dict[str, float | None]:
    acted = page.get('acted') or float('inf')
    loading = [t for t in page['tasks'] if t['start'] < acted]
    using = [t for t in page['tasks'] if t['start'] >= acted]
    return {
        **_lcp(page),
        'fcp': page['fcp'],
        'tbt': _blocked(loading, page['fcp']),
        'freeze_loading': _longest(loading),
        'cls': _layout_shift(page['shifts']),
        **_interaction(page['events']),
        'freeze_using': _longest(using),
    }


def _nothing(*keys: str) -> dict[str, float | None]:
    """Not seen is not the same as 0 ms."""
    found: dict[str, float | None] = {}
    for key in keys:
        found[key] = None
    return found


def _lcp(page: Json) -> dict[str, float | None]:
    lcp = page['lcp']
    if not lcp:
        return _nothing('lcp', *LCP_PARTS)
    time, first_byte = float(lcp['time']), float(page['ttfb'])
    start = end = first_byte
    for resource in page['resources']:
        if lcp['url'] and resource['url'] == lcp['url']:
            start = max(first_byte, float(resource['start']))
            end = min(time, max(start, float(resource['end'])))
            break
    parts = (first_byte, start - first_byte, end - start, time - end)
    return {'lcp': time, **dict(zip(LCP_PARTS, parts, strict=True))}


def _blocked(tasks: list[Json], fcp: float | None) -> float:
    after = fcp or 0
    return sum(
        max(
            0,
            task['start']
            + task['duration']
            - max(task['start'], after)
            - LONG_TASK_MS,
        )
        for task in tasks
    )


def _longest(tasks: list[Json]) -> float:
    return max([0.0, *(float(task['duration']) for task in tasks)])


def _layout_shift(shifts: list[Json]) -> float:
    worst = burst = 0.0
    first = last = float('-inf')
    for shift in sorted(shifts, key=lambda s: s['time']):
        time = shift['time']
        if time - last > SHIFT_GAP_MS or time - first > SHIFT_BURST_MS:
            burst, first = 0.0, time
        burst += float(shift['value'])
        last = time
        worst = max(worst, burst)
    return worst


def _interaction(events: list[Json]) -> dict[str, float | None]:
    keys = (
        'interaction',
        'interaction_waiting',
        'interaction_running',
        'interaction_drawing',
    )
    groups: dict[int, list[Json]] = defaultdict(list)
    for event in events:
        groups[event['id']].append(event)
    if not groups:
        return _nothing(*keys)
    slowest = max(
        groups.values(),
        key=lambda group: max(e['duration'] for e in group),
    )
    longest = max(slowest, key=lambda e: e['duration'])
    end = float(longest['start'] + longest['duration'])
    start = float(longest['start'])
    # A press and its click share an id but start at different times.
    slowest = [e for e in slowest if e['run'] >= start]
    run = min(float(e['run']) for e in slowest)
    done = min(end, max(float(e['done']) for e in slowest))
    parts = (end - start, run - start, done - run, end - done)
    return dict(zip(keys, parts, strict=True))


def functions(profile: Json, start: float, end: float) -> list[Json]:
    """Time per function between two trace clock times, in microseconds."""
    nodes = {node['id']: node for node in profile['nodes']}
    parents: dict[int, int] = {
        child: node['id']
        for node in profile['nodes']
        for child in node.get('children', ())
    }
    own: dict[tuple[str, str], float] = defaultdict(float)
    total: dict[tuple[str, str], float] = defaultdict(float)
    for sample, ms in _sample_times(profile, start, end):
        stack = []
        node_id: int | None = sample
        while node_id is not None:
            stack.append(_function(nodes[node_id]['callFrame']))
            node_id = parents.get(node_id)
        own[stack[0]] += ms
        for function in set(stack):
            total[function] += ms
    return sorted(
        (
            {
                'name': name,
                'where': where,
                'own': round(own[name, where], 1),
                'total': round(ms, 1),
            }
            for (name, where), ms in total.items()
            # Chrome's own helpers have addresses too, but not of the web.
            if where.startswith('http')
        ),
        key=lambda f: -f['own'],
    )


def _sample_times(
    profile: Json,
    start: float,
    end: float,
) -> Iterable[tuple[int, float]]:
    """Each sample lasts until the next one is taken."""
    time = profile['startTime']
    times = [time := time + delta for delta in profile['timeDeltas']]
    for index, sample in enumerate(profile['samples']):
        until = times[index + 1] if index + 1 < len(times) else end
        inside = min(until, end) - max(times[index], start)
        if inside > 0:
            yield sample, inside / US_PER_MS


def _function(frame: Json) -> tuple[str, str]:
    """A profile counts lines and columns from 0; a trace from 1."""
    url = frame['url']
    where = f'{url}:{frame["lineNumber"] + 1}' if url else ''
    if url and frame.get('columnNumber', -1) >= 0 and not frame['lineNumber']:
        where += f':{frame["columnNumber"] + 1}'
    return str(frame['functionName']) or '(anonymous)', where


def main_thread(trace: list[Json]) -> tuple[float, list[Json]]:
    """When the page was opened, and the spans of the thread it runs on."""
    opened = [
        event
        for event in trace
        if event['name'] == 'navigationStart' and _is_the_page(event)
    ]
    if not opened:
        return 0, []
    page = max(opened, key=lambda e: e['ts'])
    threads = {
        event['tid']
        for event in trace
        if event['name'] == 'thread_name'
        and event['pid'] == page['pid']
        and event['args'].get('name') == 'CrRendererMain'
    }
    return page['ts'], [
        event
        for event in trace
        if event['ph'] == 'X'
        and event['pid'] == page['pid']
        and event['tid'] in threads
    ]


def _is_the_page(event: Json) -> bool:
    """Frames inside the page, and Chrome's own windows, open as well."""
    data = event['args'].get('data', {})
    url = str(data.get('documentLoaderURL', ''))
    return bool(data.get('isOutermostMainFrame')) and url.startswith('http')


def long_tasks(
    trace: list[Json],
    acted: float | None = None,
    most: int = 3,
) -> list[Json]:
    """The longest tasks, in use and while loading apart.

    Together, a slow start would push the slow tap off the list.
    """
    opened, spans = main_thread(trace)
    tasks = sorted(
        (
            _describe(e, spans, opened)
            for e in spans
            if e['name'] == 'RunTask'
            and e.get('dur', 0) > LONG_TASK_MS * US_PER_MS
            and _ends(e) > opened
        ),
        key=lambda task: -task['duration'],
    )
    if acted is None:
        return tasks[:most]
    using = [task for task in tasks if task['start'] >= acted]
    loading = [task for task in tasks if task['start'] < acted]
    return [{**task, 'in_use': True} for task in using[:most]] + loading[:most]


def _describe(task: Json, spans: list[Json], opened: float) -> Json:
    end = task['ts'] + task['dur']
    inside = [
        event
        for event in spans
        if event['name'] in WORK
        and event['ts'] >= task['ts']
        and event['ts'] + event.get('dur', 0) <= end
    ]
    return {
        'start': round((task['ts'] - opened) / US_PER_MS),
        'duration': round(task['dur'] / US_PER_MS),
        'from_us': task['ts'],
        'to_us': end,
        'work': _work(task, inside),
        'forced': _forced(inside),
    }


def _work(task: Json, inside: list[Json]) -> dict[str, int]:
    """Own time per kind: a span's time less the spans nested in it."""
    own: dict[str, float] = defaultdict(float)
    open_spans: list[Json] = []
    for event in sorted(inside, key=lambda e: (e['ts'], -e.get('dur', 0))):
        duration = event.get('dur', 0)
        while open_spans and _ends(open_spans[-1]) <= event['ts']:
            open_spans.pop()
        if open_spans:
            own[WORK[open_spans[-1]['name']]] -= duration
        own[WORK[event['name']]] += duration
        open_spans.append(event)
    own['other'] = task['dur'] - sum(own.values())
    return {
        kind: round(us / US_PER_MS)
        for kind, us in sorted(own.items(), key=lambda item: -item[1])
        if round(us / US_PER_MS) > 0
    }


def _ends(event: Json) -> float:
    return float(event['ts'] + event.get('dur', 0))


def _forced(inside: list[Json]) -> list[Json]:
    """Layout that script asked for, by the line that asked."""
    sites: dict[tuple[str, str], list[float]] = defaultdict(list)
    for event in inside:
        args = event.get('args', {})
        stack = (args.get('beginData') or {}).get('stackTrace')
        if event['name'] in FORCED and stack:
            top = stack[0]
            name = top.get('functionName') or '(anonymous)'
            where = f'{top["url"]}:{top["lineNumber"]}'
            sites[name, where].append(event.get('dur', 0) / US_PER_MS)
    return sorted(
        (
            {
                'name': name,
                'where': where,
                'ms': round(sum(times)),
                'times': len(times),
            }
            for (name, where), times in sites.items()
            if round(sum(times)) > 0
        ),
        key=lambda site: -site['ms'],
    )


def unused_code(coverage: list[Json]) -> list[Json]:
    found = []
    for script in coverage:
        ranges = [r for f in script['functions'] for r in f['ranges']]
        if not script['url'] or not ranges:
            continue
        size = max(r['endOffset'] for r in ranges)
        # Inner ranges are shorter, so painting long to short leaves each
        # byte with the count of the innermost range around it.
        used = bytearray(size)
        for r in sorted(
            ranges,
            key=lambda r: r['startOffset'] - r['endOffset'],
        ):
            length = r['endOffset'] - r['startOffset']
            mark = b'\x01' if r['count'] else b'\x00'
            used[r['startOffset'] : r['endOffset']] = mark * length
        found.append(
            {'url': script['url'], 'size': size, 'unused': used.count(0)},
        )
    return sorted(found, key=lambda s: -s['unused'])


def is_local(url: str) -> bool:
    host = urlsplit(url).hostname or ''
    if host == 'localhost' or host.endswith('.localhost'):
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def looks_like_dev(urls: Iterable[str]) -> bool:
    return any(mark in url for url in urls for mark in DEV_MARKS)
