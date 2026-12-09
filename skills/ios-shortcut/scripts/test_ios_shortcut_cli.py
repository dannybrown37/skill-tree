"""Tests for the ios-shortcut plist checker."""

import plistlib
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

import pytest

from ios_shortcut_cli import EXIT_OK, EXIT_PROBLEMS, EXIT_USAGE, check, main

HERE = Path(__file__).resolve().parent
EXAMPLES_MD = HERE.parent / 'references' / 'EXAMPLES.md'

A = 'AAAAAAAA-AAAA-AAAA-AAAA-AAAAAAAAAAAA'
B = 'BBBBBBBB-BBBB-BBBB-BBBB-BBBBBBBBBBBB'
G = 'CCCCCCCC-CCCC-CCCC-CCCC-CCCCCCCCCCCC'
H = 'DDDDDDDD-DDDD-DDDD-DDDD-DDDDDDDDDDDD'
PLACEHOLDER = '￼'
IF = 'is.workflow.actions.conditional'
REPEAT = 'is.workflow.actions.repeat.count'


def action(identifier: str, **params: object) -> dict[str, Any]:
    return {
        'WFWorkflowActionIdentifier': identifier,
        'WFWorkflowActionParameters': params,
    }


def text(uuid: str) -> dict[str, Any]:
    return action('is.workflow.actions.gettext', UUID=uuid)


def token(string: str, attachments: dict[str, Any]) -> dict[str, Any]:
    return {
        'Value': {'attachmentsByRange': attachments, 'string': string},
        'WFSerializationType': 'WFTextTokenString',
    }


def ref(uuid: str) -> dict[str, Any]:
    return {'OutputName': 'Text', 'OutputUUID': uuid, 'Type': 'ActionOutput'}


def show(value: Any) -> dict[str, Any]:  # noqa: ANN401
    return action('is.workflow.actions.showresult', Text=value)


def flow(identifier: str, group: str, mode: Any) -> dict[str, Any]:  # noqa: ANN401
    return action(identifier, GroupingIdentifier=group, WFControlFlowMode=mode)


def shortcut(actions: list[Any]) -> dict[str, Any]:
    return {'WFWorkflowActions': actions, 'WFWorkflowName': 'Test'}


def write(tmp_path: Path, data: Any, fmt: plistlib.PlistFormat) -> Path:  # noqa: ANN401
    path = tmp_path / 'test.shortcut'
    path.write_bytes(plistlib.dumps(data, fmt=fmt))
    return path


def problems_for(tmp_path: Path, data: Any) -> list[str]:  # noqa: ANN401
    return check(write(tmp_path, data, plistlib.FMT_XML))


@pytest.mark.parametrize(
    'fmt',
    [plistlib.FMT_XML, plistlib.FMT_BINARY],
    ids=['xml', 'binary'],
)
def test_a_wired_shortcut_is_clean_in_either_format(
    tmp_path: Path,
    fmt: plistlib.PlistFormat,
) -> None:
    data = shortcut([text(A), show(token(PLACEHOLDER, {'{0, 1}': ref(A)}))])
    assert check(write(tmp_path, data, fmt)) == []


def test_nested_control_flow_is_clean(tmp_path: Path) -> None:
    data = shortcut(
        [
            flow(REPEAT, G, 0),
            flow(IF, H, 0),
            flow(IF, H, 1),
            flow(IF, H, 2),
            flow(REPEAT, G, 2),
        ],
    )
    assert problems_for(tmp_path, data) == []


@pytest.mark.parametrize(
    ('content', 'expected'),
    [
        (b'not a plist at all', 'not a valid plist'),
        (b'', 'not a valid plist'),
        (plistlib.dumps(['a', 'list']), 'missing WFWorkflowActions'),
        (plistlib.dumps({'WFWorkflowName': 'x'}), 'missing WFWorkflowActions'),
        (
            plistlib.dumps({'WFWorkflowActions': 'nope'}),
            'WFWorkflowActions is not an array',
        ),
    ],
    ids=['garbage', 'empty', 'root-list', 'no-actions', 'actions-not-array'],
)
def test_file_level_problems(
    tmp_path: Path,
    content: bytes,
    expected: str,
) -> None:
    path = tmp_path / 'bad.shortcut'
    path.write_bytes(content)
    problems = check(path)
    assert len(problems) == 1
    assert expected in problems[0]


@pytest.mark.parametrize(
    ('actions', 'expected'),
    [
        pytest.param(
            ['just a string'],
            ['actions[0]: not a dict'],
            id='action-not-dict',
        ),
        pytest.param(
            [{'WFWorkflowActionParameters': {}}],
            ['actions[0]: missing WFWorkflowActionIdentifier'],
            id='missing-identifier',
        ),
        pytest.param(
            [
                {
                    'WFWorkflowActionIdentifier': 'x',
                    'WFWorkflowActionParameters': [],
                },
            ],
            ['actions[0]: WFWorkflowActionParameters is not a dict'],
            id='params-not-dict',
        ),
        pytest.param(
            [text(A.lower())],
            ['actions[0]: UUID is not an uppercase UUID'],
            id='lowercase-uuid',
        ),
        pytest.param(
            [text('not-a-uuid')],
            ['actions[0]: UUID is not an uppercase UUID'],
            id='malformed-uuid',
        ),
        pytest.param(
            [text(A), show(token(PLACEHOLDER, {'{0, 1}': ref(A.lower())}))],
            ['actions[1]: OutputUUID is not an uppercase UUID'],
            id='lowercase-output-uuid',
        ),
        pytest.param(
            [flow(IF, G.lower(), 0), flow(IF, G.lower(), 2)],
            [
                'actions[0]: GroupingIdentifier is not an uppercase UUID',
                'actions[1]: GroupingIdentifier is not an uppercase UUID',
            ],
            id='lowercase-grouping',
        ),
        pytest.param(
            [show(token(PLACEHOLDER, {'{0, 1}': ref(A)})), text(A)],
            [
                (f'actions[0]: OutputUUID {A} refers forward to actions[1]'),
            ],
            id='forward-ref',
        ),
        pytest.param(
            [text(A), show(token(PLACEHOLDER, {'{0, 1}': ref(B)}))],
            [
                (f'actions[1]: OutputUUID {B} matches no action'),
            ],
            id='dangling-ref',
        ),
        pytest.param(
            [
                show(
                    {
                        'Value': ref(B),
                        'WFSerializationType': 'WFTextTokenAttachment',
                    },
                ),
            ],
            [
                (f'actions[0]: OutputUUID {B} matches no action'),
            ],
            id='dangling-ref-in-attachment',
        ),
        pytest.param(
            [flow(IF, G, '0'), flow(IF, G, 2)],
            ['actions[0]: WFControlFlowMode is not an integer'],
            id='mode-string',
        ),
        pytest.param(
            [flow(IF, G, True), flow(IF, G, 2)],  # noqa: FBT003
            ['actions[0]: WFControlFlowMode is not an integer'],
            id='mode-bool',
        ),
        pytest.param(
            [flow(IF, G, 0), flow(IF, G, 3)],
            ['actions[1]: WFControlFlowMode 3 is not 0, 1 or 2'],
            id='mode-out-of-range',
        ),
        pytest.param(
            [flow(IF, G, 0)],
            [
                (
                    'actions[0]: control-flow start has no end '
                    f'(GroupingIdentifier {G})'
                ),
            ],
            id='start-without-end',
        ),
        pytest.param(
            [flow(IF, G, 2)],
            ['actions[0]: control-flow end has no open start'],
            id='end-without-start',
        ),
        pytest.param(
            [flow(IF, G, 1)],
            ['actions[0]: control-flow middle is outside its group'],
            id='middle-outside-group',
        ),
        pytest.param(
            [flow(IF, G, 0), flow(IF, G, 2), flow(IF, G, 1)],
            ['actions[2]: control-flow middle is outside its group'],
            id='middle-after-end',
        ),
        pytest.param(
            [flow(IF, G, 0), flow(REPEAT, G, 2)],
            [
                (
                    f'actions[1]: control-flow end is {REPEAT} but its start '
                    f'(actions[0]) is {IF}'
                ),
            ],
            id='mismatched-identifier',
        ),
        pytest.param(
            [
                flow(IF, G, 0),
                flow(REPEAT, H, 0),
                flow(IF, G, 2),
                flow(REPEAT, H, 2),
            ],
            [
                (
                    'actions[2]: control-flow end closes '
                    f'{G} while {H} (actions[1]) is still open'
                ),
                'actions[3]: control-flow end has no open start',
            ],
            id='interleaved-groups',
        ),
        pytest.param(
            [action(IF, WFControlFlowMode=0)],
            ['actions[0]: WFControlFlowMode without GroupingIdentifier'],
            id='mode-without-grouping',
        ),
        pytest.param(
            [text(A), show(token(PLACEHOLDER, {'0, 1': ref(A)}))],
            ["actions[1]: attachmentsByRange key '0, 1' is not {n, m}"],
            id='range-key-no-braces',
        ),
        pytest.param(
            [text(A), show(token(PLACEHOLDER, {'{0,1}': ref(A)}))],
            ["actions[1]: attachmentsByRange key '{0,1}' is not {n, m}"],
            id='range-key-no-space',
        ),
        pytest.param(
            [text(A), show(token('no placeholder', {'{0, 1}': ref(A)}))],
            ['actions[1]: 0 U+FFFC placeholders for 1 attachments'],
            id='too-few-placeholders',
        ),
        pytest.param(
            [text(A), show(token(PLACEHOLDER * 2, {'{0, 1}': ref(A)}))],
            ['actions[1]: 2 U+FFFC placeholders for 1 attachments'],
            id='too-many-placeholders',
        ),
        pytest.param(
            [
                text(A),
                show({'Value': {'attachmentsByRange': {'{0, 1}': ref(A)}}}),
            ],
            ['actions[1]: 0 U+FFFC placeholders for 1 attachments'],
            id='missing-string',
        ),
        pytest.param(
            [text(A), text(A)],
            [f'actions[1]: UUID {A} duplicates actions[0]'],
            id='duplicate-uuid',
        ),
        pytest.param(
            [show({'Value': {'attachmentsByRange': [], 'string': ''}})],
            ['actions[0]: attachmentsByRange is not a dict'],
            id='attachments-not-dict',
        ),
    ],
)
def test_action_problems(
    tmp_path: Path,
    actions: list[Any],
    expected: list[str],
) -> None:
    problems = problems_for(tmp_path, shortcut(actions))
    assert problems == [f'{tmp_path / "test.shortcut"}: {e}' for e in expected]


@pytest.mark.parametrize(
    ('actions', 'expected'),
    [
        pytest.param(
            [flow(IF, {'not': 'a string'}, 0)],
            ['actions[0]: GroupingIdentifier is not an uppercase UUID'],
            id='grouping-is-dict',
        ),
        pytest.param(
            [flow(IF, G, [0]), flow(IF, G, 2)],
            ['actions[0]: WFControlFlowMode is not an integer'],
            id='mode-is-list',
        ),
        pytest.param(
            [text(A), show(token(PLACEHOLDER, {'{0, 1}': ref(['x'])}))],
            ['actions[1]: OutputUUID is not an uppercase UUID'],
            id='output-uuid-is-list',
        ),
    ],
)
def test_unhashable_values_are_reported_not_crashed_on(
    tmp_path: Path,
    actions: list[Any],
    expected: list[str],
) -> None:
    problems = problems_for(tmp_path, shortcut(actions))
    assert problems == [f'{tmp_path / "test.shortcut"}: {e}' for e in expected]


def test_deeply_nested_parameters_do_not_crash(tmp_path: Path) -> None:
    depth = 5000
    nested = (
        '<dict><key>Value</key>' * depth
        + f'<dict><key>OutputUUID</key><string>{B}</string></dict>'
        + '</dict>' * depth
    )
    path = tmp_path / 'deep.shortcut'
    path.write_text(
        '<plist version="1.0"><dict><key>WFWorkflowActions</key><array>'
        '<dict><key>WFWorkflowActionIdentifier</key><string>x</string>'
        f'<key>WFWorkflowActionParameters</key>{nested}</dict>'
        '</array></dict></plist>',
    )
    assert check(path) == [
        f'{path}: actions[0]: OutputUUID {B} matches no action',
    ]


def test_a_self_referencing_binary_plist_terminates(tmp_path: Path) -> None:
    data = plistlib.dumps(shortcut([text(A)]), fmt=plistlib.FMT_BINARY)
    path = tmp_path / 'cycle.shortcut'
    path.write_bytes(make_params_cyclic(data))
    assert check(path) == [
        f'{path}: actions[0]: UUID is not an uppercase UUID',
    ]


def make_params_cyclic(data: bytes) -> bytes:
    """Point the UUID value's object ref back at the params dict itself."""
    trailer = data[-32:]
    ref_size = trailer[7]
    assert ref_size == 1
    loaded = plistlib.loads(data)
    assert loaded['WFWorkflowActions'][0]['WFWorkflowActionParameters']
    params_header = 0xD1  # dict with one entry: {UUID: <ref>}
    start = data.index(bytes([params_header]))
    body = bytearray(data)
    key_ref = body[start + 1]
    value_ref = body[start + 2]
    assert key_ref != value_ref
    body[start + 2] = object_index_of(data, start)
    return bytes(body)


def object_index_of(data: bytes, offset: int) -> int:
    trailer = data[-32:]
    offset_size = trailer[6]
    num_objects = int.from_bytes(trailer[8:16], 'big')
    table = int.from_bytes(trailer[24:32], 'big')
    for i in range(num_objects):
        entry = data[table + i * offset_size : table + (i + 1) * offset_size]
        if int.from_bytes(entry, 'big') == offset:
            return i
    msg = 'object not in offset table'
    raise AssertionError(msg)


def example_plists() -> list[Any]:
    blocks = re.findall(
        r'```xml\n(<\?xml.*?)```',
        EXAMPLES_MD.read_text(encoding='utf-8'),
        flags=re.DOTALL,
    )
    return [
        pytest.param(block, id=f'example-{i + 1}')
        for i, block in enumerate(blocks)
    ]


def test_every_full_example_was_found() -> None:
    assert len(example_plists()) == 5


@pytest.mark.parametrize('xml', example_plists())
def test_upstream_examples_pass(tmp_path: Path, xml: str) -> None:
    path = tmp_path / 'example.shortcut'
    path.write_text(xml, encoding='utf-8')
    assert check(path) == []


def test_main_exits_zero_when_clean(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = write(tmp_path, shortcut([text(A)]), plistlib.FMT_XML)
    assert main(['check', str(path)]) == EXIT_OK
    assert 'ok' in capsys.readouterr().out


def test_main_exits_one_and_prints_problems(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    path = write(tmp_path, shortcut([text('bad')]), plistlib.FMT_XML)
    assert main(['check', str(path)]) == EXIT_PROBLEMS
    assert (
        'actions[0]: UUID is not an uppercase UUID' in capsys.readouterr().out
    )


def test_main_checks_every_file_given(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    good = write(tmp_path, shortcut([text(A)]), plistlib.FMT_XML)
    bad = tmp_path / 'bad.shortcut'
    bad.write_bytes(b'garbage')
    assert main(['check', str(good), str(bad)]) == EXIT_PROBLEMS
    out = capsys.readouterr().out
    assert f'{good}: ok' in out
    assert f'{bad}: not a valid plist' in out


@pytest.mark.parametrize(
    'argv',
    [[], ['check'], ['check', '/no/such/file.shortcut']],
    ids=['bare', 'check-no-file', 'missing-file'],
)
def test_usage_errors_exit_two(
    argv: list[str],
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(argv) == EXIT_USAGE
    assert capsys.readouterr().err


def test_a_directory_is_not_a_file(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert main(['check', str(tmp_path)]) == EXIT_USAGE
    assert 'not a file' in capsys.readouterr().err


def test_bare_run_prints_help(capsys: pytest.CaptureFixture[str]) -> None:
    main([])
    assert 'usage:' in capsys.readouterr().err


def test_version_runs_from_anywhere(tmp_path: Path) -> None:
    result = subprocess.run(
        [str(HERE / 'ios-shortcut'), '--version'],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0
    assert result.stdout.startswith('ios-shortcut ')


def test_wrapper_runs_the_checker(tmp_path: Path) -> None:
    path = write(tmp_path, shortcut([text(A)]), plistlib.FMT_BINARY)
    result = subprocess.run(
        [
            sys.executable,
            str(HERE / 'ios_shortcut_cli.py'),
            'check',
            str(path),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == EXIT_OK
