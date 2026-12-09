"""Tests for the top-level `skill-tree` CLI."""

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))

import skill_tree_cli as cli

REPO_ROOT = Path(__file__).parent.parent
WRAPPER = REPO_ROOT / 'scripts' / 'skill-tree'


@pytest.fixture
def fake_root(tmp_path: Path) -> Path:
    """A miniature skill-tree checkout: two skills, one with a CLI."""
    skills = tmp_path / 'skills'

    plain = skills / 'verify'
    plain.mkdir(parents=True)
    (plain / 'SKILL.md').write_text(
        '---\n'
        'name: verify\n'
        'description: "Invoke before answering whether something works."\n'
        'user-invocable: true\n'
        '---\n'
        '\n'
        '# Verify\n'
        '\n'
        'Answer, then prove the answer.\n',
    )

    with_cli = skills / 'backlog'
    (with_cli / 'scripts').mkdir(parents=True)
    (with_cli / 'SKILL.md').write_text(
        '---\nname: backlog\ndescription: Shared work items.\n---\n'
        '\n# Backlog\n',
    )

    human_only = skills / 'bro'
    human_only.mkdir(parents=True)
    (human_only / 'SKILL.md').write_text(
        '---\n'
        'name: bro\n'
        'description: "Restate the last message plainly"\n'
        'user-invocable: true\n'
        'disable-model-invocation: true\n'
        '---\n'
        '\n'
        '# Bro\n',
    )

    agent_only = skills / 'screenshot'
    agent_only.mkdir(parents=True)
    (agent_only / 'SKILL.md').write_text(
        '---\n'
        'name: screenshot\n'
        'description: "Look at the user\'s screen"\n'
        '---\n'
        '\n'
        '# Screenshot\n',
    )
    wrapper = with_cli / 'scripts' / 'backlog'
    wrapper.write_text(
        '#!/usr/bin/env bash\n'
        'if [[ ${1:-} == --help ]]; then\n'
        '  echo "usage: backlog [-h] [--json] {add,pop} ..."\n'
        '  echo "  --json      machine-readable output"\n'
        '  exit 0\n'
        'fi\n'
        'if [[ ${1:-} == add && ${2:-} == --help ]]; then\n'
        '  echo "usage: backlog add [-h] [--dry-run] ITEM"\n'
        '  exit 0\n'
        'fi\n'
        'echo "backlog ran: $*"\n',
    )
    wrapper.chmod(0o755)

    return tmp_path


def run_cli(*args: str, root: Path | None = None) -> tuple[int, str, str]:
    """Invoke main() in-process, capturing what it wrote."""
    import contextlib
    import io

    out, err = io.StringIO(), io.StringIO()
    with (
        contextlib.redirect_stdout(out),
        contextlib.redirect_stderr(err),
    ):
        code = cli.main(list(args), root=root)
    return code, out.getvalue(), err.getvalue()


class TestFindSkills:
    def test_reads_name_and_description_from_frontmatter(
        self,
        fake_root: Path,
    ) -> None:
        skills = cli.find_skills(fake_root)

        assert [s.name for s in skills] == [
            'backlog',
            'bro',
            'screenshot',
            'verify',
        ]
        assert skills[3].description.startswith('Invoke before answering')

    def test_flags_which_skills_ship_an_executable_cli(
        self,
        fake_root: Path,
    ) -> None:
        by_name = {s.name: s for s in cli.find_skills(fake_root)}

        assert by_name['backlog'].cli is not None
        assert by_name['verify'].cli is None

    def test_unescapes_quotes_inside_a_quoted_description(
        self,
        fake_root: Path,
    ) -> None:
        skill_md = fake_root / 'skills' / 'verify' / 'SKILL.md'
        skill_md.write_text(
            skill_md.read_text().replace(
                'something works.',
                'something \\"works\\".',
            ),
        )

        by_name = {s.name: s for s in cli.find_skills(fake_root)}

        assert by_name['verify'].description.endswith('"works".')

    def test_no_skills_directory_is_not_an_error(self, tmp_path: Path) -> None:
        assert cli.find_skills(tmp_path) == []

    def test_parses_invocation_flags(self, fake_root: Path) -> None:
        by_name = {s.name: s for s in cli.find_skills(fake_root)}

        # verify: user-invocable=true, no disable-model-invocation → both
        assert by_name['verify'].user_invocable is True
        assert by_name['verify'].model_invocable is True

        # bro: user-invocable=true, disable-model-invocation=true → human only
        assert by_name['bro'].user_invocable is True
        assert by_name['bro'].model_invocable is False

        # screenshot: no user-invocable → agent only
        assert by_name['screenshot'].user_invocable is False
        assert by_name['screenshot'].model_invocable is True

        # backlog: no flags → agent only (default)
        assert by_name['backlog'].user_invocable is False
        assert by_name['backlog'].model_invocable is True

    def test_skips_directories_without_a_skill_md(
        self,
        fake_root: Path,
    ) -> None:
        (fake_root / 'skills' / 'not-a-skill').mkdir()

        assert 'not-a-skill' not in {
            s.name for s in cli.find_skills(fake_root)
        }


class TestList:
    def test_lists_every_skill_with_its_description(
        self,
        fake_root: Path,
    ) -> None:
        code, out, _ = run_cli('list', root=fake_root)

        assert code == 0
        assert 'backlog' in out
        assert 'verify' in out
        assert 'Shared work items.' in out

    def test_marks_the_skills_that_have_a_cli(self, fake_root: Path) -> None:
        _, out, _ = run_cli('list', root=fake_root)

        backlog_line = next(
            line for line in out.splitlines() if 'backlog' in line
        )
        assert 'CLI' in backlog_line
        assert not any(
            'CLI' in line for line in out.splitlines() if 'verify' in line
        )

    def test_user_filter_shows_only_user_invocable(
        self,
        fake_root: Path,
    ) -> None:
        _, out, _ = run_cli('list', '--user', root=fake_root)

        assert 'verify' in out
        assert 'bro' in out
        assert 'backlog' not in out
        assert 'screenshot' not in out

    def test_agent_filter_shows_only_model_invocable(
        self,
        fake_root: Path,
    ) -> None:
        _, out, _ = run_cli('list', '--agent', root=fake_root)

        assert 'verify' in out
        assert 'screenshot' in out
        assert 'backlog' in out
        assert 'bro' not in out

    def test_json_output_is_machine_readable(self, fake_root: Path) -> None:
        _, out, _ = run_cli('list', '--json', root=fake_root)

        payload = json.loads(out)
        assert [entry['name'] for entry in payload] == [
            'backlog',
            'bro',
            'screenshot',
            'verify',
        ]
        assert payload[0]['cli'].endswith('skills/backlog/scripts/backlog')
        assert payload[3]['cli'] is None
        # bro: user-invocable + disable-model-invocation → user only
        assert payload[1]['user_invocable'] is True
        assert payload[1]['model_invocable'] is False
        # screenshot: no flags → agent only
        assert payload[2]['user_invocable'] is False
        assert payload[2]['model_invocable'] is True


class TestOverview:
    """A bare `skill-tree` has to show the whole surface, not half of it."""

    @pytest.mark.parametrize('args', [(), ('help',), ('--help',), ('-h',)])
    def test_names_every_command(
        self,
        fake_root: Path,
        args: tuple[str, ...],
    ) -> None:
        code, out, _ = run_cli(*args, root=fake_root)

        assert code == 0
        for command in (
            'list',
            'show',
            'doctor',
            'install',
            'dev',
            'check',
            'stats',
            'test',
        ):
            assert command in out

    def test_also_lists_the_skills(self, fake_root: Path) -> None:
        _, out, _ = run_cli(root=fake_root)

        assert 'verify' in out
        assert 'Shared work items.' in out

    def test_names_the_skill_clis_reachable_by_name(
        self,
        fake_root: Path,
    ) -> None:
        _, out, _ = run_cli(root=fake_root)

        assert 'Skill CLIs (skill-tree <name> [args]):\n  backlog' in out

    def test_a_leading_flag_still_belongs_to_list(
        self,
        fake_root: Path,
    ) -> None:
        _, out, _ = run_cli('--json', root=fake_root)

        assert json.loads(out)[0]['name'] == 'backlog'


class TestShow:
    def test_prints_the_skill_md_body(self, fake_root: Path) -> None:
        code, out, _ = run_cli('show', 'verify', root=fake_root)

        assert code == 0
        assert '# Verify' in out
        assert 'Answer, then prove the answer.' in out

    def test_omits_frontmatter_by_default(self, fake_root: Path) -> None:
        _, out, _ = run_cli('show', 'verify', root=fake_root)

        assert 'user-invocable' not in out

    def test_raw_keeps_the_frontmatter(self, fake_root: Path) -> None:
        _, out, _ = run_cli('show', 'verify', '--raw', root=fake_root)

        assert 'user-invocable: true' in out

    def test_unknown_skill_is_an_error_that_names_the_real_ones(
        self,
        fake_root: Path,
    ) -> None:
        code, _, err = run_cli('show', 'nope', root=fake_root)

        assert code == 1
        assert 'nope' in err
        assert 'nope' in err
        assert 'backlog' in err


class TestRun:
    def test_delegates_to_the_skills_own_cli(self, fake_root: Path) -> None:
        result = subprocess.run(
            [sys.executable, str(cli.__file__), 'backlog', 'claim', '-a'],
            capture_output=True,
            text=True,
            env={'SKILL_TREE_ROOT': str(fake_root), 'PATH': '/usr/bin:/bin'},
            check=False,
        )

        assert result.returncode == 0
        assert 'backlog ran: claim -a' in result.stdout

    def test_propagates_the_delegated_exit_code(self, fake_root: Path) -> None:
        failure_code = 3
        wrapper = fake_root / 'skills' / 'backlog' / 'scripts' / 'backlog'
        wrapper.write_text(f'#!/usr/bin/env bash\nexit {failure_code}\n')
        wrapper.chmod(0o755)

        code, _, _ = run_cli('backlog', root=fake_root)

        assert code == failure_code

    def test_a_skill_without_a_cli_says_so(self, fake_root: Path) -> None:
        code, _, err = run_cli('verify', root=fake_root)

        assert code == 1
        assert 'no CLI' in err
        assert 'skill-tree show verify' in err

    def test_passes_help_flags_through_to_the_skills_cli(
        self,
        fake_root: Path,
    ) -> None:
        """Ours is only the *leading* -h -- the rest is the skill's."""
        result = subprocess.run(
            [sys.executable, str(cli.__file__), 'backlog', '--help'],
            capture_output=True,
            text=True,
            env={'SKILL_TREE_ROOT': str(fake_root), 'PATH': '/usr/bin:/bin'},
            check=False,
        )

        assert result.returncode == 0
        assert 'usage: backlog' in result.stdout
        assert 'Usage: skill-tree' not in result.stdout

    def test_unknown_subcommand_is_an_error(self, fake_root: Path) -> None:
        code, _, err = run_cli('nonsense', root=fake_root)

        assert code == 1
        assert 'nonsense' in err


def _fake_dev_link(root: Path, status: str) -> None:
    """Stand in for dev_link.sh, which needs a real plugin install."""
    scripts = root / 'scripts'
    scripts.mkdir(exist_ok=True)
    script = scripts / 'dev_link.sh'
    script.write_text(f'#!/usr/bin/env bash\necho "{status}"\n')
    script.chmod(0o755)


class TestDevModeIndicator:
    """Dev mode changes which copy of the repo Claude runs -- say so."""

    @pytest.mark.parametrize(
        ('status', 'expected'),
        [
            ('Dev mode ON  (/x -> /y)', 'ON'),
            ('Dev mode OFF (real install at /x)', 'OFF'),
            ('something unexpected', '?'),
        ],
    )
    def test_overview_flags_the_dev_command(
        self,
        fake_root: Path,
        status: str,
        expected: str,
    ) -> None:
        _fake_dev_link(fake_root, status)

        _, out, _ = run_cli(root=fake_root)

        dev_line = next(
            line for line in out.splitlines() if line.strip().startswith('dev')
        )
        assert f'[dev mode {expected}]' in dev_line

    def test_overview_stays_quiet_without_dev_link(
        self,
        fake_root: Path,
    ) -> None:
        _, out, _ = run_cli(root=fake_root)

        assert 'dev mode' not in out


class TestDoctor:
    def test_reports_the_checkout_and_each_skill_cli(
        self,
        fake_root: Path,
    ) -> None:
        code, out, _ = run_cli('doctor', root=fake_root)

        assert code == 0
        assert str(fake_root) in out
        assert 'backlog' in out

    def test_reports_copilot_as_uninstalled(
        self,
        fake_root: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        monkeypatch.setenv('HOME', str(tmp_path / 'empty-home'))

        _, out, _ = run_cli('doctor', root=fake_root)

        assert 'Copilot    not installed' in out

    def test_counts_linked_copilot_skills(
        self,
        fake_root: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        home = tmp_path / 'home'
        skills_dir = home / '.copilot' / 'skills'
        skills_dir.mkdir(parents=True)
        (skills_dir / 'backlog').symlink_to(fake_root / 'skills' / 'backlog')
        monkeypatch.setenv('HOME', str(home))

        _, out, _ = run_cli('doctor', root=fake_root)

        assert '1/4 skills linked, hooks missing' in out

    @pytest.mark.parametrize(
        ('ours', 'expected'),
        [(True, True), (False, False)],
        ids=['our-cli', 'same-name-other-binary'],
    )
    def test_on_path_means_this_skills_cli(
        self,
        fake_root: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
        *,
        ours: bool,
        expected: bool,
    ) -> None:
        bin_dir = tmp_path / 'bin'
        bin_dir.mkdir()
        cli_path = fake_root / 'skills' / 'backlog' / 'scripts' / 'backlog'
        if ours:
            (bin_dir / 'backlog').symlink_to(cli_path)
        else:
            (bin_dir / 'backlog').write_text('#!/bin/sh\n')
            (bin_dir / 'backlog').chmod(0o755)
        monkeypatch.setenv('PATH', str(bin_dir))

        _, out, _ = run_cli('doctor', root=fake_root)

        assert ('backlog (also on PATH)' in out) is expected

    def test_notices_the_hook_config(
        self,
        fake_root: Path,
        tmp_path: Path,
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        home = tmp_path / 'home'
        hooks = home / '.copilot' / 'hooks'
        hooks.mkdir(parents=True)
        (hooks / 'skill-tree.json').write_text('{}')
        monkeypatch.setenv('HOME', str(home))

        _, out, _ = run_cli('doctor', root=fake_root)

        assert 'hooks on' in out


class TestRealRepo:
    """The CLI has to work against this checkout, not just a fixture."""

    def test_lists_this_repos_skills(self) -> None:
        names = {s.name for s in cli.find_skills(REPO_ROOT)}

        assert {'handoff', 'verify'} <= names
        assert 'screenshot' not in names

    def test_wrapper_is_executable_and_lists_skills(self) -> None:
        result = subprocess.run(
            [str(WRAPPER), 'list'],
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0, result.stderr
        assert 'verify' in result.stdout

    def test_every_command_a_playbook_shows_exists(self) -> None:
        # `skill-tree hooks` outlived the rename to debug-hooks by weeks:
        # nothing ran it, so nothing noticed the playbook's only command
        # had stopped resolving.
        known = {
            *cli.BUILTIN_COMMANDS,
            *cli.DELEGATED,
            *(s.name for s in cli.find_skills(REPO_ROOT) if s.cli),
        }
        shown = {
            (skill_md.parent.name, match.group(1))
            for skill_md in (REPO_ROOT / 'skills').glob('*/SKILL.md')
            for match in re.finditer(
                r'^\s*skill-tree ([a-z0-9][a-z0-9-]*)',
                skill_md.read_text(),
                re.MULTILINE,
            )
        }

        assert shown, 'no playbook shows a skill-tree command any more'
        assert {pair for pair in shown if pair[1] not in known} == set()

    def test_stats_is_delegated_to_its_own_script(self) -> None:
        result = subprocess.run(
            [str(WRAPPER), 'stats', '--version'],
            capture_output=True,
            text=True,
            check=False,
        )

        assert result.returncode == 0, result.stderr
        assert result.stdout.startswith('skill-tree stats ')

    def test_stats_flags_are_completable(self) -> None:
        _, out, _ = run_cli('__complete', 'stats', '--', root=REPO_ROOT)

        assert {'--days', '--json'} <= set(out.split())


class TestVersion:
    def test_reads_the_version_from_the_plugin_manifest(
        self,
        fake_root: Path,
    ) -> None:
        manifest = fake_root / '.claude-plugin'
        manifest.mkdir()
        (manifest / 'plugin.json').write_text('{"version": "9.9.9"}')
        assert cli.version(fake_root) == '9.9.9'

    @pytest.mark.parametrize(
        'contents',
        [None, 'not json', '{"name": "skill-tree"}'],
        ids=['missing', 'unparseable', 'no-version-key'],
    )
    def test_an_unreadable_manifest_is_unknown_not_a_crash(
        self,
        fake_root: Path,
        contents: str | None,
    ) -> None:
        if contents is not None:
            manifest = fake_root / '.claude-plugin'
            manifest.mkdir()
            (manifest / 'plugin.json').write_text(contents)
        assert cli.version(fake_root) == 'unknown'

    @pytest.mark.parametrize('flag', ['--version', '-V'])
    def test_the_flag_prints_a_version_and_exits_zero(
        self,
        fake_root: Path,
        capsys: pytest.CaptureFixture[str],
        flag: str,
    ) -> None:
        manifest = fake_root / '.claude-plugin'
        manifest.mkdir()
        (manifest / 'plugin.json').write_text('{"version": "9.9.9"}')

        assert cli.main([flag], root=fake_root) == 0
        assert capsys.readouterr().out == 'skill-tree 9.9.9\n'

    def test_the_flag_beats_the_leading_flag_route_to_list(
        self,
        fake_root: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        cli.main(['--version'], root=fake_root)
        assert 'verify' not in capsys.readouterr().out

    def test_version_after_a_skill_name_belongs_to_that_skill(
        self,
        fake_root: Path,
        capsys: pytest.CaptureFixture[str],
    ) -> None:
        assert cli.main(['backlog', '--version'], root=fake_root) == 0
        assert 'skill-tree' not in capsys.readouterr().out

    def test_the_wrapper_reports_a_version_with_no_config(
        self,
        tmp_path: Path,
    ) -> None:
        # An empty HOME stands in for "no config, no credentials"; PATH
        # stays real because the wrapper legitimately needs `uv`.
        env = {'PATH': os.environ['PATH'], 'HOME': str(tmp_path)}
        result = subprocess.run(
            [str(WRAPPER), '--version'],
            capture_output=True,
            text=True,
            check=False,
            env=env,
        )
        assert result.returncode == 0
        assert result.stdout.startswith('skill-tree ')
        assert 'unknown' not in result.stdout


class TestComplete:
    """`__complete` is the single source of truth the bash glue calls."""

    def _candidates(self, root: Path, *words: str) -> list[str]:
        code, out, _ = run_cli('__complete', *words, root=root)
        assert code == 0
        return out.split()

    def test_first_word_offers_commands_and_skill_clis(
        self,
        fake_root: Path,
    ) -> None:
        candidates = self._candidates(fake_root, '')

        assert {'list', 'show', 'doctor', 'test', 'help'} <= set(candidates)
        assert {'install', 'dev', 'check', 'stats'} <= set(candidates)
        assert 'backlog' in candidates

    def test_first_word_offers_skills_without_a_cli(
        self,
        fake_root: Path,
    ) -> None:
        # `skill-tree verify` errors, but the error points at
        # `skill-tree show verify` -- so completing to it teaches the
        # surface rather than leaving the tab key dead.
        assert 'verify' in self._candidates(fake_root, '')

    def test_never_suggests_itself(self, fake_root: Path) -> None:
        assert '__complete' not in self._candidates(fake_root, '')

    @pytest.mark.parametrize(
        ('partial', 'expected'),
        [
            ('d', ['doctor', 'dev']),
            ('sh', ['show']),
            ('ba', ['backlog']),
            ('zzz', []),
        ],
    )
    def test_filters_by_the_partial_word(
        self,
        fake_root: Path,
        partial: str,
        expected: list[str],
    ) -> None:
        assert sorted(self._candidates(fake_root, partial)) == sorted(expected)

    def test_a_leading_dash_offers_the_top_level_flags(
        self,
        fake_root: Path,
    ) -> None:
        candidates = self._candidates(fake_root, '-')

        assert {'--help', '--version'} <= set(candidates)
        assert 'list' not in candidates

    def test_show_completes_every_skill_cli_or_not(
        self,
        fake_root: Path,
    ) -> None:
        # `show` reads the playbook, so a CLI-less skill is valid here.
        candidates = self._candidates(fake_root, 'show', '')
        assert '--raw' in candidates
        assert 'backlog' in candidates
        assert 'verify' in candidates

    def test_list_completes_its_flags(self, fake_root: Path) -> None:
        candidates = self._candidates(fake_root, 'list', '')
        assert '--json' in candidates
        assert '--user' in candidates
        assert '--agent' in candidates

    def test_asks_a_sub_cli_what_it_accepts(
        self,
        fake_root: Path,
    ) -> None:
        # Scraped from the sub-CLI's own --help, so it can't drift.
        assert self._candidates(fake_root, 'backlog', '') == [
            'add',
            'pop',
            '--json',
        ]

    def test_filters_sub_cli_candidates_by_the_partial_word(
        self,
        fake_root: Path,
    ) -> None:
        assert self._candidates(fake_root, 'backlog', '--j') == ['--json']

    def test_offers_only_flags_past_the_sub_command(
        self,
        fake_root: Path,
    ) -> None:
        # `add --help`, not the CLI's own --help: different flag list.
        assert self._candidates(fake_root, 'backlog', 'add', '') == [
            '--dry-run',
        ]

    def test_a_sub_cli_that_cannot_be_asked_offers_nothing(
        self,
        fake_root: Path,
    ) -> None:
        (fake_root / 'skills' / 'backlog' / 'scripts' / 'backlog').chmod(0o644)

        assert self._candidates(fake_root, 'backlog', '') == []

    def test_completes_a_delegated_scripts_flags(
        self,
        fake_root: Path,
    ) -> None:
        scripts = fake_root / 'scripts'
        scripts.mkdir(exist_ok=True)
        installer = scripts / 'install.sh'
        installer.write_text(
            '#!/usr/bin/env bash\necho "Usage: install.sh [--claude]"\n',
        )
        installer.chmod(0o755)

        assert self._candidates(fake_root, 'install', '--c') == ['--claude']

    def test_a_second_argument_to_show_offers_nothing(
        self,
        fake_root: Path,
    ) -> None:
        assert self._candidates(fake_root, 'show', 'verify', '') == []

    def test_a_playbook_skill_has_nothing_to_ask(
        self,
        fake_root: Path,
    ) -> None:
        assert self._candidates(fake_root, 'verify', '') == []

    def test_no_words_behaves_like_an_empty_partial(
        self,
        fake_root: Path,
    ) -> None:
        assert 'list' in self._candidates(fake_root)


COMPLETION = REPO_ROOT / 'scripts' / 'completions' / 'skill-tree.bash'


def _comp_reply(fake_root: Path, tmp_path: Path, *words: str) -> list[str]:
    """Drive the real bash completion function the way bash would."""
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir(exist_ok=True)
    shim = bin_dir / 'skill-tree'
    shim.write_text(
        f'#!/usr/bin/env bash\n'
        f'exec {sys.executable} {REPO_ROOT / "scripts" / "skill_tree_cli.py"}'
        f' "$@"\n',
    )
    shim.chmod(0o755)

    quoted = ' '.join(f"'{word}'" for word in ('skill-tree', *words))
    script = (
        f'source {COMPLETION}\n'
        f'COMP_WORDS=({quoted})\n'
        f'COMP_CWORD={len(words)}\n'
        f'_skill_tree_complete\n'
        f'printf "%s\\n" "${{COMPREPLY[@]}}"\n'
    )
    result = subprocess.run(
        ['bash', '-c', script],
        capture_output=True,
        text=True,
        env={
            'PATH': f'{bin_dir}:/usr/bin:/bin',
            'HOME': str(tmp_path),
            'SKILL_TREE_ROOT': str(fake_root),
        },
        check=False,
    )
    assert result.returncode == 0, result.stderr
    return result.stdout.split()


class TestBashCompletion:
    def test_completes_a_partial_command(
        self,
        fake_root: Path,
        tmp_path: Path,
    ) -> None:
        assert sorted(_comp_reply(fake_root, tmp_path, 'sh')) == ['show']

    def test_completes_a_skill_name_after_show(
        self,
        fake_root: Path,
        tmp_path: Path,
    ) -> None:
        assert _comp_reply(fake_root, tmp_path, 'show', 've') == ['verify']

    def test_an_empty_word_offers_everything(
        self,
        fake_root: Path,
        tmp_path: Path,
    ) -> None:
        assert 'doctor' in _comp_reply(fake_root, tmp_path, '')

    def test_completes_a_sub_clis_flag(
        self,
        fake_root: Path,
        tmp_path: Path,
    ) -> None:
        assert _comp_reply(fake_root, tmp_path, 'backlog', '--j') == ['--json']

    def test_falls_back_to_filenames_when_the_cli_has_nothing(
        self,
        fake_root: Path,
        tmp_path: Path,
    ) -> None:
        # Sub-CLIs mostly take a path; offering nothing would be worse
        # than the completion bash does by default.
        (tmp_path / 'zzz-target.txt').touch()

        reply = _comp_reply(fake_root, tmp_path, 'verify', f'{tmp_path}/zzz-')

        assert reply == [str(tmp_path / 'zzz-target.txt')]
