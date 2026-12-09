#!/usr/bin/env python3
"""Check a Shortcuts plist for the mistakes that make an import fail.

Reads XML or binary plists with the standard library only. It checks
structure and wiring -- UUID form, variable references, control-flow
groups, text-token attachments -- not whether an action identifier or
parameter exists, which only the Shortcuts app knows.
"""

import argparse
import json
import plistlib
import re
import sys
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

EXIT_OK = 0
EXIT_PROBLEMS = 1
EXIT_USAGE = 2

# The 8-4-4-4-12 shape, uppercase. Not hex-only: the upstream examples,
# which import, use placeholder IDs like GGGGGGGG-GGGG-...
UUID_RE = re.compile(
    r'[0-9A-Z]{8}-[0-9A-Z]{4}-[0-9A-Z]{4}-[0-9A-Z]{4}-[0-9A-Z]{12}',
)
RANGE_KEY_RE = re.compile(r'\{\d+, \d+\}')
PLACEHOLDER = '￼'
START, MIDDLE, END = 0, 1, 2
ROLE = {START: 'start', MIDDLE: 'middle', END: 'end'}


@dataclass(frozen=True)
class Problem:
    """One finding, anchored to an action index or the whole file."""

    index: int | None
    message: str

    def render(self, path: Path) -> str:
        if self.index is None:
            return f'{path}: {self.message}'
        return f'{path}: actions[{self.index}]: {self.message}'


@dataclass(frozen=True)
class FlowStep:
    index: int
    identifier: object
    group: str
    mode: int | None


def walk(value: object) -> Iterator[dict[Any, Any]]:
    """Every dict nested in `value`, once each.

    Iterative and identity-tracked because a binary plist can share or
    cycle objects, and a hostile file can nest past the recursion limit.
    """
    seen: set[int] = set()
    stack = [value]
    while stack:
        item = stack.pop()
        if id(item) in seen:
            continue
        if isinstance(item, dict):
            seen.add(id(item))
            yield item
            stack.extend(reversed(list(item.values())))
        elif isinstance(item, list):
            seen.add(id(item))
            stack.extend(reversed(item))


def is_uuid(value: object) -> bool:
    return isinstance(value, str) and UUID_RE.fullmatch(value) is not None


def check_attachments(index: int, node: dict[Any, Any]) -> list[Problem]:
    attachments = node['attachmentsByRange']
    if not isinstance(attachments, dict):
        return [Problem(index, 'attachmentsByRange is not a dict')]
    # Range offsets are not checked against placeholder positions: the
    # upstream Weather example points one past its U+FFFC and is
    # presented as importable, so exact offsets may not be required.
    problems = [
        Problem(index, f'attachmentsByRange key {key!r} is not {{n, m}}')
        for key in attachments
        if not (isinstance(key, str) and RANGE_KEY_RE.fullmatch(key))
    ]
    string = node.get('string')
    placeholders = string.count(PLACEHOLDER) if isinstance(string, str) else 0
    if placeholders != len(attachments):
        problems.append(
            Problem(
                index,
                f'{placeholders} U+FFFC placeholders for '
                f'{len(attachments)} attachments',
            ),
        )
    return problems


def check_references(
    index: int,
    params: dict[Any, Any],
    defined_at: dict[str, int],
) -> list[Problem]:
    problems: list[Problem] = []
    for node in walk(params):
        if 'attachmentsByRange' in node:
            problems.extend(check_attachments(index, node))
        if 'OutputUUID' not in node:
            continue
        target = node['OutputUUID']
        if not is_uuid(target):
            problems.append(
                Problem(index, 'OutputUUID is not an uppercase UUID'),
            )
            continue
        source = defined_at.get(target)
        if source is None:
            message = f'OutputUUID {target} matches no action'
        elif source == index:
            message = f'OutputUUID {target} refers to its own action'
        elif source > index:
            message = (
                f'OutputUUID {target} refers forward to actions[{source}]'
            )
        else:
            continue
        problems.append(Problem(index, message))
    return problems


def check_flow(steps: list[FlowStep]) -> list[Problem]:
    """Balance start/middle/end groups as a stack, like nested blocks."""
    problems: list[Problem] = []
    open_steps: list[FlowStep] = []
    for step in steps:
        if step.mode is None:
            continue
        if step.mode == START:
            open_steps.append(step)
            continue
        role = ROLE[step.mode]
        position = next(
            (
                i
                for i in range(len(open_steps) - 1, -1, -1)
                if open_steps[i].group == step.group
            ),
            None,
        )
        if position is None:
            message = (
                'control-flow end has no open start'
                if step.mode == END
                else 'control-flow middle is outside its group'
            )
            problems.append(Problem(step.index, message))
            continue
        start = open_steps[position]
        if start.identifier != step.identifier:
            problems.append(
                Problem(
                    step.index,
                    f'control-flow {role} is {step.identifier} but its start '
                    f'(actions[{start.index}]) is {start.identifier}',
                ),
            )
        if position != len(open_steps) - 1:
            inner = open_steps[-1]
            verb = 'closes' if step.mode == END else 'continues'
            problems.append(
                Problem(
                    step.index,
                    f'control-flow {role} {verb} {step.group} while '
                    f'{inner.group} (actions[{inner.index}]) is still open',
                ),
            )
        if step.mode == END:
            del open_steps[position:]
    problems.extend(
        Problem(
            step.index,
            f'control-flow start has no end (GroupingIdentifier {step.group})',
        )
        for step in open_steps
    )
    return problems


def load(path: Path) -> tuple[list[Any] | None, Problem | None]:
    try:
        root = plistlib.loads(path.read_bytes())
    except Exception as error:
        return None, Problem(None, f'not a valid plist ({error})')
    if not isinstance(root, dict) or 'WFWorkflowActions' not in root:
        return None, Problem(None, 'missing WFWorkflowActions')
    actions = root['WFWorkflowActions']
    if not isinstance(actions, list):
        return None, Problem(None, 'WFWorkflowActions is not an array')
    return actions, None


def read_flow(
    index: int,
    identifier: object,
    params: dict[Any, Any],
) -> tuple[Problem | None, FlowStep | None]:
    """This action's place in a control-flow group, if it has one."""
    mode = params['WFControlFlowMode']
    group = params.get('GroupingIdentifier')
    if group is None:
        return Problem(
            index,
            'WFControlFlowMode without GroupingIdentifier',
        ), None
    if not isinstance(group, str):
        return None, None
    if isinstance(mode, bool) or not isinstance(mode, int):
        problem = Problem(index, 'WFControlFlowMode is not an integer')
    elif mode not in ROLE:
        problem = Problem(index, f'WFControlFlowMode {mode} is not 0, 1 or 2')
    else:
        return None, FlowStep(index, identifier, group, mode)
    return problem, FlowStep(index, identifier, group, None)


def index_actions(
    actions: list[Any],
) -> tuple[list[Problem], list[tuple[int, dict[Any, Any]]], dict[str, int]]:
    """Shape problems, the well-formed actions, and where each UUID lives."""
    problems: list[Problem] = []
    parsed: list[tuple[int, dict[Any, Any]]] = []
    defined_at: dict[str, int] = {}
    for index, item in enumerate(actions):
        if not isinstance(item, dict):
            problems.append(Problem(index, 'not a dict'))
            continue
        if 'WFWorkflowActionIdentifier' not in item:
            problems.append(
                Problem(index, 'missing WFWorkflowActionIdentifier'),
            )
        params = item.get('WFWorkflowActionParameters', {})
        if not isinstance(params, dict):
            problems.append(
                Problem(index, 'WFWorkflowActionParameters is not a dict'),
            )
            continue
        parsed.append((index, params))
        if 'UUID' in params:
            uuid = params['UUID']
            if not is_uuid(uuid):
                problems.append(
                    Problem(index, 'UUID is not an uppercase UUID'),
                )
            elif uuid in defined_at:
                problems.append(
                    Problem(
                        index,
                        f'UUID {uuid} duplicates actions[{defined_at[uuid]}]',
                    ),
                )
            else:
                defined_at[uuid] = index
    return problems, parsed, defined_at


def check_actions(actions: list[Any]) -> list[Problem]:
    problems, parsed, defined_at = index_actions(actions)
    steps: list[FlowStep] = []
    for index, params in parsed:
        problems.extend(check_references(index, params, defined_at))
        group = params.get('GroupingIdentifier')
        if group is not None and not is_uuid(group):
            problems.append(
                Problem(index, 'GroupingIdentifier is not an uppercase UUID'),
            )
        if 'WFControlFlowMode' in params:
            identifier = actions[index].get('WFWorkflowActionIdentifier')
            problem, step = read_flow(index, identifier, params)
            problems.extend([problem] if problem else [])
            steps.extend([step] if step else [])
    # One bad mode would cascade into balance errors for its whole
    # group; the mode error alone is the useful report.
    unreliable = {step.group for step in steps if step.mode is None}
    problems.extend(
        check_flow([step for step in steps if step.group not in unreliable]),
    )
    return sorted(problems, key=lambda problem: problem.index or 0)


def check(path: Path) -> list[str]:
    """Every problem in the shortcut at `path`, one rendered line each."""
    actions, problem = load(path)
    problems = [problem] if problem else check_actions(actions or [])
    return [p.render(path) for p in problems]


def version() -> str:
    """This checkout's plugin version, or `unknown` outside one."""
    manifest = (
        Path(__file__).resolve().parents[3] / '.claude-plugin' / 'plugin.json'
    )
    try:
        return str(json.loads(manifest.read_text())['version'])
    except (OSError, ValueError, KeyError, TypeError):
        return 'unknown'


def build_parser() -> tuple[argparse.ArgumentParser, argparse.ArgumentParser]:
    parser = argparse.ArgumentParser(
        prog='ios-shortcut',
        description='Check Apple Shortcuts plists (.shortcut files).',
        epilog='Signing is separate: on macOS, `shortcuts sign` (Apple).',
    )
    parser.add_argument(
        '--version',
        action='version',
        version=f'ios-shortcut {version()}',
    )
    subparsers = parser.add_subparsers(dest='command')
    check_parser = subparsers.add_parser(
        'check',
        help='report structural problems; exit 0 clean, 1 problems, 2 usage',
        description='Report structural problems in XML or binary plists.',
    )
    check_parser.add_argument(
        'files',
        nargs='*',
        type=Path,
        help='.shortcut / .plist files to check',
    )
    return parser, check_parser


def main(argv: Sequence[str] | None = None) -> int:
    """Entry point. 0 clean, 1 problems found, 2 usage error."""
    parser, check_parser = build_parser()
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))
    if args.command != 'check':
        parser.print_help(sys.stderr)
        return EXIT_USAGE
    if not args.files:
        check_parser.print_help(sys.stderr)
        return EXIT_USAGE
    unusable = [path for path in args.files if not path.is_file()]
    for path in unusable:
        reason = 'not a file' if path.exists() else 'no such file'
        print(f'ios-shortcut: {path}: {reason}', file=sys.stderr)
    if unusable:
        return EXIT_USAGE

    status = EXIT_OK
    for path in args.files:
        lines = check(path)
        if lines:
            status = EXIT_PROBLEMS
            print('\n'.join(lines))
        else:
            print(f'{path}: ok')
    return status


if __name__ == '__main__':
    sys.exit(main())
