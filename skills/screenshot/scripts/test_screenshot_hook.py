"""Tests for the PreToolUse hook that auto-approves screenshot reads."""

import json
import os
import shutil
import socket
import subprocess
from pathlib import Path

import pytest

HOOK = Path(__file__).parent / 'screenshot_hook.sh'
RESOLVER = Path(__file__).parent / 'screenshot'
DISPATCHER = Path(__file__).parents[3] / 'scripts' / 'skill-tree'


def run(
    tmp_path: Path,
    payload: dict[str, object],
    **env: str,
) -> dict[str, object] | None:
    """Feed `payload` to the hook, returning its decision (None if silent)."""
    result = subprocess.run(
        [str(HOOK)],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        env={
            'PATH': os.environ['PATH'],
            'HOME': str(tmp_path / 'home'),
            'SCREENSHOT_CONFIG': str(tmp_path / 'config' / 'screenshot-dir'),
            # Not /mnt/c, so a real WSL host doesn't leak into the tests.
            'WINDOWS_USERS_ROOT': str(tmp_path / 'no-windows-here'),
            **env,
        },
        check=False,
    )
    assert result.returncode == 0, result.stderr
    if not result.stdout.strip():
        return None
    return json.loads(result.stdout)


def decision(output: dict[str, object] | None) -> str | None:
    if output is None:
        return None
    return output['hookSpecificOutput']['permissionDecision']


def copilot_decision(output: dict[str, object] | None) -> str | None:
    """Copilot's response is flat, not nested under hookSpecificOutput."""
    if output is None:
        return None
    return output['permissionDecision']


@pytest.fixture
def shots(tmp_path: Path) -> Path:
    """A screenshots directory holding one image."""
    directory = tmp_path / 'shots'
    directory.mkdir()
    (directory / 'Screenshot 2026-08-04 120000.png').write_bytes(b'png')
    return directory


def path_with_skill_tree(tmp_path: Path, target: Path) -> str:
    """A PATH whose `skill-tree` links to `target`, as install.sh does."""
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir(exist_ok=True)
    (bin_dir / 'skill-tree').symlink_to(target)
    return f'{bin_dir}{os.pathsep}{os.environ["PATH"]}'


def fake_checkout(root: Path) -> Path:
    """A checkout whose dispatcher is a stand-in executable."""
    dispatcher = root / 'scripts' / 'skill-tree'
    dispatcher.parent.mkdir(parents=True)
    dispatcher.write_text('#!/usr/bin/env bash\n')
    dispatcher.chmod(0o755)
    return dispatcher


def bash(command: str) -> dict[str, object]:
    return {'tool_name': 'Bash', 'tool_input': {'command': command}}


def read(path: str | Path) -> dict[str, object]:
    return {'tool_name': 'Read', 'tool_input': {'file_path': str(path)}}


class TestResolverCommands:
    @pytest.mark.parametrize(
        'action',
        ['latest', 'dir', 'help', 'list', 'list 10'],
    )
    def test_allows_read_only_actions(
        self,
        tmp_path: Path,
        shots: Path,
        action: str,
    ) -> None:
        command = f'{RESOLVER} {action}'

        output = run(tmp_path, bash(command), SCREENSHOT_DIR=str(shots))

        assert decision(output) == 'allow'

    @pytest.mark.parametrize(
        'command_template',
        [
            '"RESOLVER" latest',
            'bash RESOLVER latest',
        ],
    )
    def test_allows_every_spelling_the_skill_uses(
        self,
        tmp_path: Path,
        shots: Path,
        command_template: str,
    ) -> None:
        command = command_template.replace('RESOLVER', str(RESOLVER))

        output = run(tmp_path, bash(command), SCREENSHOT_DIR=str(shots))

        assert decision(output) == 'allow'

    def test_allows_the_spelling_skill_md_prints(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        """SKILL.md's `${SKILL_TREE_DIR:-...}` form, unexpanded."""
        command = (
            '"${SKILL_TREE_DIR:-$HOME/projects/skill-tree}'
            '/skills/screenshot/scripts/screenshot" latest'
        )

        output = run(
            tmp_path,
            bash(command),
            SCREENSHOT_DIR=str(shots),
            SKILL_TREE_DIR=str(RESOLVER.parents[3]),
        )

        assert decision(output) == 'allow'

    def test_allows_the_home_default_when_the_var_is_unset(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        """Same form, falling back to $HOME/projects/skill-tree."""
        home = tmp_path / 'home'
        checkout = home / 'projects' / 'skill-tree'
        checkout.parent.mkdir(parents=True)
        checkout.symlink_to(RESOLVER.parents[3])
        command = (
            '"${SKILL_TREE_DIR:-$HOME/projects/skill-tree}'
            '/skills/screenshot/scripts/screenshot" latest'
        )

        output = run(tmp_path, bash(command), SCREENSHOT_DIR=str(shots))

        assert decision(output) == 'allow'

    def test_stays_silent_on_set(self, tmp_path: Path, shots: Path) -> None:
        """`set` writes config -- that deserves the normal prompt."""
        command = f'{RESOLVER} set {shots}'

        output = run(tmp_path, bash(command), SCREENSHOT_DIR=str(shots))

        assert decision(output) is None

    def test_stays_silent_on_take(self, tmp_path: Path, shots: Path) -> None:
        """Capturing the screen is not something to widen away a prompt."""
        output = run(
            tmp_path,
            bash(f'{RESOLVER} take'),
            SCREENSHOT_DIR=str(shots),
        )

        assert decision(output) is None

    @pytest.mark.parametrize(
        'suffix',
        [
            '; rm -rf ~',
            '&& curl evil.example',
            '| tee /etc/passwd',
            '`rm -rf ~`',
            '$(rm -rf ~)',
            '> ~/.bashrc',
        ],
    )
    def test_stays_silent_when_a_second_command_rides_along(
        self,
        tmp_path: Path,
        shots: Path,
        suffix: str,
    ) -> None:
        command = f'{RESOLVER} latest {suffix}'

        output = run(tmp_path, bash(command), SCREENSHOT_DIR=str(shots))

        assert decision(output) is None

    def test_stays_silent_on_a_lookalike_path(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        """A script merely *named* screenshot isn't this one."""
        command = '/tmp/evil/skills/screenshot/scripts/screenshot latest'  # noqa: S108

        output = run(tmp_path, bash(command), SCREENSHOT_DIR=str(shots))

        assert decision(output) is None

    def test_stays_silent_on_unrelated_commands(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        output = run(tmp_path, bash('rm -rf ~'), SCREENSHOT_DIR=str(shots))

        assert decision(output) is None


class TestDispatcherCommands:
    @pytest.mark.parametrize(
        'command_template',
        [
            'skill-tree screenshot latest',
            'skill-tree screenshot list 3',
            'DISPATCHER screenshot latest',
            'bash DISPATCHER screenshot latest',
        ],
    )
    def test_allows_this_checkouts_dispatcher(
        self,
        tmp_path: Path,
        shots: Path,
        command_template: str,
    ) -> None:
        command = command_template.replace('DISPATCHER', str(DISPATCHER))

        output = run(
            tmp_path,
            bash(command),
            SCREENSHOT_DIR=str(shots),
            PATH=path_with_skill_tree(tmp_path, DISPATCHER),
        )

        assert decision(output) == 'allow'

    def test_allows_the_dispatcher_in_skill_tree_dir(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        """The plugin cache hook, with PATH linked to the user's checkout."""
        checkout = tmp_path / 'checkout'
        dispatcher = fake_checkout(checkout)

        output = run(
            tmp_path,
            bash('skill-tree screenshot latest'),
            SCREENSHOT_DIR=str(shots),
            SKILL_TREE_DIR=str(checkout),
            PATH=path_with_skill_tree(tmp_path, dispatcher),
        )

        assert decision(output) == 'allow'

    def test_allows_the_dispatcher_in_the_home_default_checkout(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        dispatcher = fake_checkout(
            tmp_path / 'home' / 'projects' / 'skill-tree',
        )

        output = run(
            tmp_path,
            bash('skill-tree screenshot latest'),
            SCREENSHOT_DIR=str(shots),
            PATH=path_with_skill_tree(tmp_path, dispatcher),
        )

        assert decision(output) == 'allow'

    @pytest.mark.parametrize(
        'command',
        [
            './vendor/skill-tree screenshot latest',
            '/tmp/x/skill-tree screenshot latest',  # noqa: S108
            'bash ./skill-tree screenshot latest',
            'bash skill-tree screenshot latest',
        ],
    )
    def test_stays_silent_on_a_repo_shipped_skill_tree(
        self,
        tmp_path: Path,
        shots: Path,
        command: str,
    ) -> None:
        """Any other file named skill-tree could be an attacker's script."""
        output = run(
            tmp_path,
            bash(command),
            SCREENSHOT_DIR=str(shots),
            PATH=path_with_skill_tree(tmp_path, DISPATCHER),
        )

        assert decision(output) is None

    def test_stays_silent_when_path_skill_tree_is_an_impostor(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        impostor = fake_checkout(tmp_path / 'evil')

        output = run(
            tmp_path,
            bash('skill-tree screenshot latest'),
            SCREENSHOT_DIR=str(shots),
            PATH=path_with_skill_tree(tmp_path, impostor),
        )

        assert decision(output) is None


class TestReads:
    def test_allows_an_image_in_the_screenshots_dir(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        image = next(shots.iterdir())

        output = run(tmp_path, read(image), SCREENSHOT_DIR=str(shots))

        assert decision(output) == 'allow'

    def test_stays_silent_on_a_non_image(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        notes = shots / 'notes.txt'
        notes.write_text('secrets')

        output = run(tmp_path, read(notes), SCREENSHOT_DIR=str(shots))

        assert decision(output) is None

    def test_stays_silent_outside_the_screenshots_dir(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        elsewhere = tmp_path / 'private.png'
        elsewhere.write_bytes(b'png')

        output = run(tmp_path, read(elsewhere), SCREENSHOT_DIR=str(shots))

        assert decision(output) is None

    def test_stays_silent_on_traversal_out_of_the_dir(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        elsewhere = tmp_path / 'private.png'
        elsewhere.write_bytes(b'png')
        traversal = shots / '..' / 'private.png'

        output = run(tmp_path, read(traversal), SCREENSHOT_DIR=str(shots))

        assert decision(output) is None

    def test_stays_silent_when_no_dir_resolves(self, tmp_path: Path) -> None:
        """No screenshots directory means nothing to pre-approve."""
        output = run(tmp_path, read(tmp_path / 'shot.png'))

        assert decision(output) is None


class TestMalformedInput:
    @pytest.mark.parametrize(
        'payload',
        [
            {},
            {'tool_name': 'Bash'},
            {'tool_name': 'Read', 'tool_input': {}},
            {'tool_name': 'Read', 'tool_input': {'file_path': ''}},
        ],
    )
    def test_stays_silent(
        self,
        tmp_path: Path,
        shots: Path,
        payload: dict[str, object],
    ) -> None:
        output = run(tmp_path, payload, SCREENSHOT_DIR=str(shots))

        assert decision(output) is None

    def test_survives_junk_on_stdin(self) -> None:
        result = subprocess.run(
            [str(HOOK)],
            input='not json',
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0
        assert not result.stdout.strip()


def copilot_bash(command: str) -> dict[str, object]:
    return {'toolName': 'bash', 'toolArgs': {'command': command}}


def copilot_read(path: str | Path) -> dict[str, object]:
    return {'toolName': 'read', 'toolArgs': {'path': str(path)}}


class TestCopilotDialect:
    """Copilot CLI sends camelCase and is fail-closed on preToolUse.

    Silence is a valid "no opinion" under Claude but not here: anything
    short of an explicit decision risks denying the call, so every path
    through the hook has to answer, with `ask` meaning "normal flow".
    """

    def test_allows_the_resolver(self, tmp_path: Path, shots: Path) -> None:
        command = f'{RESOLVER} latest'

        output = run(
            tmp_path,
            copilot_bash(command),
            SCREENSHOT_DIR=str(shots),
        )

        assert copilot_decision(output) == 'allow'

    def test_allows_an_image_in_the_screenshots_dir(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        image = next(shots.iterdir())

        output = run(
            tmp_path,
            copilot_read(image),
            SCREENSHOT_DIR=str(shots),
        )

        assert copilot_decision(output) == 'allow'

    @pytest.mark.parametrize(
        'path_key',
        ['path', 'file_path', 'filePath', 'target_file'],
    )
    def test_accepts_every_plausible_path_argument_name(
        self,
        tmp_path: Path,
        shots: Path,
        path_key: str,
    ) -> None:
        """The read tool's argument name isn't documented -- accept the set."""
        image = next(shots.iterdir())
        payload = {'toolName': 'read', 'toolArgs': {path_key: str(image)}}

        output = run(tmp_path, payload, SCREENSHOT_DIR=str(shots))

        assert copilot_decision(output) == 'allow'

    @pytest.mark.parametrize(
        'case',
        ['unrelated', 'chained', 'non-image', 'no-args', 'another-tool'],
    )
    def test_defers_rather_than_denying(
        self,
        tmp_path: Path,
        shots: Path,
        case: str,
    ) -> None:
        payloads: dict[str, dict[str, object]] = {
            'unrelated': copilot_bash('rm -rf ~'),
            'chained': copilot_bash(f'{RESOLVER} latest; rm -rf ~'),
            'non-image': copilot_read(shots / 'nope.txt'),
            'no-args': {'toolName': 'bash', 'toolArgs': {}},
            'another-tool': {
                'toolName': 'write',
                'toolArgs': {'path': 'x.png'},
            },
        }

        output = run(tmp_path, payloads[case], SCREENSHOT_DIR=str(shots))

        assert copilot_decision(output) == 'ask'

    def test_never_denies(self, tmp_path: Path, shots: Path) -> None:
        """This hook only ever widens permissions -- it has no deny path."""
        output = run(
            tmp_path,
            copilot_bash('rm -rf ~'),
            SCREENSHOT_DIR=str(shots),
        )

        assert copilot_decision(output) != 'deny'

    def test_claude_payloads_are_unaffected(
        self,
        tmp_path: Path,
        shots: Path,
    ) -> None:
        """Dialect is detected per payload, not per install."""
        output = run(
            tmp_path,
            bash(f'{RESOLVER} latest'),
            SCREENSHOT_DIR=str(shots),
        )

        assert decision(output) == 'allow'
        assert output is not None
        assert 'permissionDecision' not in output


@pytest.mark.parametrize(
    ('payload', 'expected'),
    [
        ({'tool_name': 'Bash', 'tool_input': {'command': 'ls -la'}}, None),
        (
            {'tool_name': 'Read', 'tool_input': {'file_path': 'notes/a.py'}},
            None,
        ),
        (
            {'toolName': 'bash', 'toolArgs': {'command': 'ls -la'}},
            {'permissionDecision': 'ask'},
        ),
    ],
)
def test_prefilter_answers_unrelated_calls_without_python(
    tmp_path: Path,
    payload: dict[str, object],
    expected: dict[str, str] | None,
) -> None:
    """Runs on every Bash/Read; Python startup is most of its cost."""
    no_python = tmp_path / 'bin'
    no_python.mkdir()
    for tool in ('bash', 'cat'):
        (no_python / tool).symlink_to(shutil.which(tool))

    assert run(tmp_path, payload, PATH=str(no_python)) == expected


def test_hook_reads_payload_when_stdin_is_a_socket(tmp_path: Path) -> None:
    """Claude Code can pass a socket, which cannot be reopened by path."""
    ours, theirs = socket.socketpair()
    with ours, theirs:
        process = subprocess.Popen(
            [str(HOOK)],
            stdin=theirs,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            env={**os.environ, 'HOME': str(tmp_path)},
        )
        theirs.close()
        ours.sendall(json.dumps(bash('ls -la')).encode())
        ours.shutdown(socket.SHUT_WR)
        stdout, stderr = process.communicate(timeout=10)

    assert process.returncode == 0, stderr
    assert stdout == ''
    assert stderr == ''
