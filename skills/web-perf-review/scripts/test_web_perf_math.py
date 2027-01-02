"""What the numbers mean: metrics from one load, and when a change is real."""

import sys
from pathlib import Path
from typing import Any

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import web_perf_math as math

MS = 1000


def page(**changes: object) -> dict[str, Any]:
    return {
        'ttfb': 100.0,
        'fcp': 500.0,
        'lcp': {'time': 1000.0, 'url': '', 'element': 'h1'},
        'resources': [],
        'shifts': [],
        'tasks': [],
        'events': [],
        **changes,
    }


@pytest.mark.parametrize(
    ('before', 'after', 'verdict'),
    [
        ([10, 11, 12, 13, 14], [5, 6, 7, 8, 9], 'faster'),
        ([5, 6, 7, 8, 9], [10, 11, 12, 13, 14], 'slower'),
        ([10, 11, 12, 13, 14], [8, 9, 9, 9, 10], 'no clear change'),
        ([10, 10, 10, 10, 90], [9, 9, 9, 9, 9], 'faster'),
        ([7, 7, 7, 7, 7], [7, 7, 7, 7, 7], 'same'),
        ([0, 0, 0, 0, 0], [0, 0, 0, 0, 0], 'same'),
        ([10, 11, 12, 13], [1, 2, 3, 4], 'too few runs'),
    ],
)
def test_a_change_counts_only_when_no_two_runs_overlap(
    before: list[float],
    after: list[float],
    verdict: str,
) -> None:
    assert math.verdict(before, after) == verdict


def test_lcp_parts_add_up_to_the_whole() -> None:
    image = {'url': 'http://x/hero.jpg', 'start': 600.0, 'end': 900.0}
    metrics = math.metrics(
        page(
            lcp={'time': 1000.0, 'url': image['url'], 'element': 'img'},
            resources=[image],
        ),
    )
    parts = [metrics[key] for key in math.LCP_PARTS]
    assert parts == [100, 500, 300, 100]
    assert sum(parts) == metrics['lcp']


def test_a_text_lcp_has_no_loading_part() -> None:
    metrics = math.metrics(page())
    assert [metrics[key] for key in math.LCP_PARTS] == [100, 0, 0, 900]


def test_a_page_with_no_lcp_says_so_instead_of_zero() -> None:
    metrics = math.metrics(page(lcp=None, fcp=None))
    assert metrics['lcp'] is None
    assert metrics['fcp'] is None
    assert metrics['lcp_first_byte'] is None


@pytest.mark.parametrize(
    ('tasks', 'blocked'),
    [
        ([(600, 50)], 0),
        ([(600, 120)], 70),
        ([(100, 300)], 0),
        ([(400, 300)], 150),
        ([(600, 120), (900, 80)], 100),
    ],
)
def test_blocked_time_is_the_part_over_50_ms_after_first_paint(
    tasks: list[tuple[int, int]],
    blocked: int,
) -> None:
    entries = [{'start': start, 'duration': ms} for start, ms in tasks]
    assert math.metrics(page(tasks=entries))['tbt'] == blocked


@pytest.mark.parametrize(
    ('shifts', 'expected'),
    [
        ([(100, 0.1), (600, 0.1)], 0.2),
        ([(100, 0.1), (1200, 0.15)], 0.15),
        ([(t * 900, 0.1) for t in range(8)], 0.6),
        ([], 0),
    ],
)
def test_shifts_add_up_inside_one_burst(
    shifts: list[tuple[int, float]],
    expected: float,
) -> None:
    entries = [{'time': time, 'value': value} for time, value in shifts]
    found = math.metrics(page(shifts=entries))['cls']
    assert found == pytest.approx(expected)


def event(
    interaction: int,
    start: float,
    run: float,
    done: float,
    duration: float,
) -> dict[str, Any]:
    return {
        'id': interaction,
        'start': start,
        'run': run,
        'done': done,
        'duration': duration,
    }


def test_the_slowest_interaction_is_split_in_three() -> None:
    metrics = math.metrics(
        page(
            events=[
                event(1, 0, 5, 10, 40),
                event(2, 1000, 1030, 1050, 200),
                event(2, 1000, 1060, 1100, 200),
            ],
        ),
    )
    assert metrics['interaction'] == 200
    assert metrics['interaction_waiting'] == 30
    assert metrics['interaction_running'] == 70
    assert metrics['interaction_drawing'] == 100


def test_a_press_before_the_click_does_not_make_waiting_negative() -> None:
    metrics = math.metrics(
        page(events=[event(1, 0, 5, 6, 40), event(1, 50, 52, 250, 300)]),
    )
    assert metrics['interaction_waiting'] == 2
    assert metrics['interaction_running'] == 198


def test_no_interaction_is_none_not_fast() -> None:
    assert math.metrics(page())['interaction'] is None


def test_freezes_are_split_at_the_interaction() -> None:
    tasks = [
        {'start': 600, 'duration': 90},
        {'start': 5000, 'duration': 210},
    ]
    metrics = math.metrics(page(tasks=tasks, acted=4000))
    assert metrics['freeze_loading'] == 90
    assert metrics['freeze_using'] == 210
    assert metrics['tbt'] == 40


def call(name: str, line: int, url: str = 'http://x/app.js') -> dict[str, Any]:
    return {'functionName': name, 'url': url, 'lineNumber': line}


PROFILE = {
    'startTime': 0,
    'nodes': [
        {'id': 1, 'callFrame': call('(root)', -1, ''), 'children': [2, 5]},
        {'id': 2, 'callFrame': call('onClick', 9), 'children': [3]},
        {'id': 3, 'callFrame': call('format', 19), 'children': [4]},
        {'id': 4, 'callFrame': call('format', 19)},
        {'id': 5, 'callFrame': call('(idle)', -1, '')},
    ],
    'samples': [5, 2, 3, 4, 5],
    'timeDeltas': [10 * MS, 10 * MS, 10 * MS, 30 * MS, 40 * MS],
}


def test_functions_are_timed_inside_the_window_only() -> None:
    found = math.functions(PROFILE, 20 * MS, 100 * MS)
    assert [(f['name'], f['own'], f['total']) for f in found] == [
        ('format', 70, 70),
        ('onClick', 10, 80),
    ]
    assert found[0]['where'] == 'http://x/app.js:20'


def span(
    name: str,
    start: float,
    duration: float,
    **args: object,
) -> dict[str, Any]:
    return {
        'name': name,
        'ph': 'X',
        'pid': 1,
        'tid': 1,
        'ts': start * MS,
        'dur': duration * MS,
        'args': args,
    }


def opened(url: str, time: float) -> dict[str, Any]:
    data = {'documentLoaderURL': url, 'isOutermostMainFrame': True}
    return {**span('navigationStart', time, 0, data=data), 'ph': 'R'}


STACK = [{'functionName': 'measure', 'url': 'http://x/a.js', 'lineNumber': 7}]
TRACE = [
    {
        'name': 'thread_name',
        'ph': 'M',
        'pid': 1,
        'tid': 1,
        'args': {'name': 'CrRendererMain'},
    },
    opened('http://x/', 1000),
    {**opened('chrome://popup/', 1500), 'pid': 2},
    {**span('RunTask', 1500, 5000), 'pid': 2},
    span('RunTask', 1100, 20),
    span('RunTask', 1200, 300),
    span('FunctionCall', 1210, 200),
    span('Layout', 1220, 50, beginData={'stackTrace': STACK}),
    span('UpdateLayoutTree', 1275, 10, beginData={'stackTrace': STACK}),
    span('Layout', 1420, 60),
    {**span('RunTask', 1200, 900), 'tid': 2},
]


def test_a_long_task_is_split_by_kind_of_work() -> None:
    [task] = math.long_tasks(TRACE)
    assert task['start'] == 200
    assert task['duration'] == 300
    assert task['work'] == {
        'script': 140,
        'layout': 110,
        'style': 10,
        'other': 40,
    }


def test_layout_inside_script_is_named_with_its_caller() -> None:
    [task] = math.long_tasks(TRACE)
    assert task['forced'] == [
        {'name': 'measure', 'where': 'http://x/a.js:7', 'ms': 60, 'times': 2},
    ]


def test_a_slow_start_does_not_hide_the_slow_tap() -> None:
    loading = [span('RunTask', 2000 + i * 500, 400) for i in range(4)]
    tap = span('RunTask', 9000, 250)
    found = math.long_tasks([*TRACE, *loading, tap], acted=7000)
    assert found[0]['duration'] == 250
    assert found[0]['in_use']
    assert [t['duration'] for t in found[1:]] == [400, 400, 400]


def test_a_trace_with_no_long_task_gives_nothing() -> None:
    assert math.long_tasks(TRACE[:5]) == []


def test_unused_code_counts_the_innermost_range() -> None:
    coverage = [
        {
            'url': 'http://x/app.js',
            'functions': [
                {
                    'ranges': [
                        {'startOffset': 0, 'endOffset': 1000, 'count': 1},
                        {'startOffset': 100, 'endOffset': 700, 'count': 0},
                    ],
                },
                {
                    'ranges': [
                        {'startOffset': 200, 'endOffset': 300, 'count': 1},
                    ],
                },
            ],
        },
        {'url': '', 'functions': []},
    ]
    assert math.unused_code(coverage) == [
        {'url': 'http://x/app.js', 'size': 1000, 'unused': 500},
    ]


@pytest.mark.parametrize(
    ('url', 'local'),
    [
        ('http://localhost:4173/', True),
        ('http://app.localhost/', True),
        ('http://127.0.0.1:80/a', True),
        ('http://[::1]:3000/', True),
        ('https://example.com/', False),
        ('http://localhost.example.com/', False),
        ('http://127.0.0.1@example.com/', False),
        ('http://192.168.1.4/', False),
    ],
)
def test_only_this_machine_counts_as_local(url: str, *, local: bool) -> None:
    assert math.is_local(url) is local


@pytest.mark.parametrize(
    ('url', 'found'),
    [
        ('http://localhost:5173/@vite/client', True),
        ('http://localhost:3000/_next/webpack-hmr', True),
        ('http://x/react-dom.development.js', True),
        ('http://x/assets/index-4f2a.js', False),
    ],
)
def test_dev_builds_are_spotted(url: str, *, found: bool) -> None:
    assert math.looks_like_dev([url]) is found
