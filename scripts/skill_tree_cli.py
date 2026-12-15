#!/usr/bin/env python3
"""One entry point for everything in this repo, from a normal shell.

Two jobs. First, the skills in here document themselves *inside* Claude
and nowhere else -- `list`/`show` put the same playbooks in a terminal, so
"what can this thing do" doesn't require starting a session. Second, the
repo's commands are scattered across scripts/ and skills/*/scripts/;
this gathers them behind one name rather than a set of paths to remember.

Sub-commands that already exist as their own script are delegated to, not
reimplemented -- this stays a dispatcher.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from dataclasses import dataclass
from pathlib import Path

FRONTMATTER_DELIMITER = '---'

# Commands that are just "run the script that already does this".
DELEGATED = {
    'install': (
        'scripts/install.sh',
        'Link skills and CLIs into ~ (--claude/--copilot; idempotent)',
    ),
    'dev': (
        'scripts/dev_link.sh',
        'Point the installed plugin at this checkout',
    ),
    'check': (
        'scripts/check_skill_structure.py',
        "Validate every skill's frontmatter and bundled scripts",
    ),
    'stats': (
        'scripts/skill_stats.py',
        'How often each skill is invoked (--days N, --json)',
    ),
}


@dataclass(frozen=True)
class Skill:
    """A skill directory, as the CLI needs to talk about it."""

    name: str
    description: str
    path: Path
    cli: Path | None
    user_invocable: bool
    model_invocable: bool


def parse_frontmatter(text: str) -> dict[str, str]:
    """Read the leading --- block as flat key/value pairs.

    Skill frontmatter is flat, so this avoids a YAML dependency (the same
    reason check_skill_structure.py parses it by hand).
    """
    lines = text.splitlines()
    if not lines or lines[0].strip() != FRONTMATTER_DELIMITER:
        return {}

    try:
        end = lines.index(FRONTMATTER_DELIMITER, 1)
    except ValueError:
        return {}

    fields: dict[str, str] = {}
    for line in lines[1:end]:
        key, separator, value = line.partition(':')
        if not separator or not line.strip() or line.lstrip().startswith('#'):
            continue
        parsed = value.strip()
        if parsed.startswith('"') and parsed.endswith('"'):
            # Descriptions are quoted precisely because they contain
            # quotes -- leaving the backslashes in shows them to a reader.
            parsed = parsed[1:-1].replace('\\"', '"')
        else:
            parsed = parsed.strip("'")
        fields[key.strip()] = parsed
    return fields


def split_frontmatter(text: str) -> str:
    """The SKILL.md body, with its frontmatter block removed."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != FRONTMATTER_DELIMITER:
        return text

    try:
        end = lines.index(FRONTMATTER_DELIMITER, 1)
    except ValueError:
        return text
    return '\n'.join(lines[end + 1 :]).lstrip('\n')


def find_skills(root: Path) -> list[Skill]:
    """Every skill under `root/skills`, alphabetically."""
    skills_root = root / 'skills'
    if not skills_root.is_dir():
        return []

    skills = []
    for skill_dir in sorted(skills_root.iterdir()):
        skill_md = skill_dir / 'SKILL.md'
        if not skill_md.is_file():
            continue

        fields = parse_frontmatter(skill_md.read_text(errors='replace'))
        # A skill's own CLI is conventionally named after the skill.
        cli = skill_dir / 'scripts' / skill_dir.name
        user_inv = fields.get('user-invocable', 'false').lower() == 'true'
        disable_model = (
            fields.get('disable-model-invocation', 'false').lower() == 'true'
        )
        skills.append(
            Skill(
                name=fields.get('name', skill_dir.name),
                description=fields.get('description', ''),
                path=skill_dir,
                cli=cli if os.access(cli, os.X_OK) else None,
                user_invocable=user_inv,
                model_invocable=not disable_model,
            ),
        )
    return skills


def _first_sentence(description: str, width: int) -> str:
    """Descriptions are written for Claude, so they run long."""
    text = description.strip()
    if len(text) <= width:
        return text
    return f'{text[: width - 1].rstrip()}…'


def cmd_list(root: Path, args: list[str]) -> int:
    skills = find_skills(root)

    if '--user' in args:
        skills = [s for s in skills if s.user_invocable]
    if '--agent' in args:
        skills = [s for s in skills if s.model_invocable]

    if '--json' in args:
        print(
            json.dumps(
                [
                    {
                        'name': skill.name,
                        'description': skill.description,
                        'path': str(skill.path),
                        'cli': str(skill.cli) if skill.cli else None,
                        'user_invocable': skill.user_invocable,
                        'model_invocable': skill.model_invocable,
                    }
                    for skill in skills
                ],
                indent=2,
            ),
        )
        return 0

    _print_skills(skills)
    return 0


def _invocation_tag(skill: Skill) -> str:
    if skill.user_invocable and not skill.model_invocable:
        return 'user'
    if skill.model_invocable and not skill.user_invocable:
        return 'agent'
    return ''


def _print_skills(skills: list[Skill]) -> None:
    name_w = max((len(skill.name) for skill in skills), default=0)
    inv_tags = [_invocation_tag(skill) for skill in skills]
    cli_tags = ['CLI' if skill.cli else '' for skill in skills]
    inv_w = max((len(t) for t in inv_tags), default=0)
    cli_w = max((len(t) for t in cli_tags), default=0)
    suffix_w = 0
    if inv_w:
        suffix_w += inv_w + 4  # 2 gap + brackets
    if cli_w:
        suffix_w += cli_w + 4
    desc_w = 96 - name_w - suffix_w
    for skill, inv, cli in zip(skills, inv_tags, cli_tags, strict=True):
        summary = _first_sentence(skill.description, desc_w).ljust(desc_w)
        parts = [f'  {skill.name.ljust(name_w)}  {summary}']
        if inv_w:
            bracket = f'[{inv}]' if inv else ''
            parts.append(f'  {bracket.rjust(inv_w + 2)}')
        if cli_w:
            bracket = f'[{cli}]' if cli else ''
            parts.append(f'  {bracket.rjust(cli_w + 2)}')
        print(''.join(parts))


def cmd_show(root: Path, args: list[str]) -> int:
    raw = '--raw' in args
    names = [arg for arg in args if not arg.startswith('-')]
    skills = {skill.name: skill for skill in find_skills(root)}

    if not names:
        print(
            f'skill-tree show: which skill? ({", ".join(skills)})',
            file=sys.stderr,
        )
        return 1

    skill = skills.get(names[0])
    if skill is None:
        print(
            f'skill-tree: no skill named "{names[0]}" '
            f'(have: {", ".join(skills)})',
            file=sys.stderr,
        )
        return 1

    text = (skill.path / 'SKILL.md').read_text()
    print(text if raw else split_frontmatter(text), end='')
    return 0


def _dev_mode(root: Path) -> str:
    """Dev-link state, best effort -- it needs a real plugin install."""
    script = root / 'scripts' / 'dev_link.sh'
    if not script.is_file():
        return 'unknown (no dev_link.sh)'

    result = subprocess.run(
        [str(script), '--status'],
        capture_output=True,
        text=True,
        check=False,
    )
    return result.stdout.strip() or result.stderr.strip() or 'unknown'


def _dev_mode_flag(root: Path) -> str:
    """`[dev mode ON]`-style tag for the overview, '' when unknowable.

    Dev mode silently changes which copy of the repo Claude loads, so
    leaving it to `doctor` means noticing far too late.
    """
    if not (root / 'scripts' / 'dev_link.sh').is_file():
        return ''

    status = _dev_mode(root)
    for state in ('ON', 'OFF'):
        if status.startswith(f'Dev mode {state}'):
            return f'  [dev mode {state}]'
    return '  [dev mode ?]'


def _copilot_state(root: Path, skills: list[Skill]) -> str:
    """How much of the Copilot-side install is actually in place.

    Copilot has no plugin manifest to inspect, so "is this wired up" is
    only answerable by looking at the symlinks install.sh would make.
    """
    home = Path.home()
    skills_dir = home / '.copilot' / 'skills'
    if not (home / '.copilot').is_dir():
        return 'not installed (no ~/.copilot)'

    linked = sum(
        1
        for skill in skills
        if (skills_dir / skill.name).is_symlink()
        and (skills_dir / skill.name).resolve()
        == (root / 'skills' / skill.name).resolve()
    )
    hooks = home / '.copilot' / 'hooks' / 'skill-tree.json'
    hook_state = 'hooks on' if hooks.is_file() else 'hooks missing'
    return f'{linked}/{len(skills)} skills linked, {hook_state}'


def cmd_doctor(root: Path, _args: list[str]) -> int:
    skills = find_skills(root)
    print(f'Checkout   {root}')
    print(f'Dev link   {_dev_mode(root)}')
    print(f'Skills     {len(skills)}')
    print(f'Copilot    {_copilot_state(root, skills)}')
    print()

    for skill in skills:
        # A skill can share its name with a system command,
        # so finding the name on PATH isn't enough.
        found = shutil.which(skill.name)
        ours = bool(
            skill.cli
            and found
            and Path(found).resolve() == skill.cli.resolve(),
        )
        on_path = ' (also on PATH)' if ours else ''
        marker = 'CLI ' if skill.cli else '    '
        print(f'  {marker}{skill.name}{on_path}')
    return 0


def cmd_test(root: Path, args: list[str]) -> int:
    # `uv` off PATH deliberately: which one is right depends on how the
    # user installed it, same as every other entry point here.
    return subprocess.run(
        [
            'uv',
            'run',
            '--with',
            'pytest',
            '--with',
            'pytest-xdist',
            'pytest',
            'scripts/',
            'skills/',
            '-q',
            *args,
        ],
        cwd=root,
        check=False,
    ).returncode


def cmd_run(_root: Path, args: list[str]) -> int:
    import flow_run  # type: ignore[import-not-found]

    return int(flow_run.main(args))


BUILTIN_COMMANDS = ('list', 'show', 'doctor', 'test', 'run', 'help')
TOP_LEVEL_FLAGS = ('--help', '--version')


def _completions(root: Path, words: list[str]) -> list[str]:
    """Candidates for the last word in `words`, unfiltered by prefix."""
    skills = find_skills(root)

    if len(words) <= 1:
        partial = words[0] if words else ''
        if partial.startswith('-'):
            return list(TOP_LEVEL_FLAGS)
        # Every skill, CLI or not: `skill-tree <playbook-skill>` errors,
        # but the error hands back `skill-tree show <name>`, which is
        # more use than a tab key that does nothing.
        return [
            *BUILTIN_COMMANDS,
            *DELEGATED,
            *(skill.name for skill in skills),
        ]

    command, rest = words[0], words[1:]
    if command == 'show' and len(rest) == 1:
        return ['--raw', *(skill.name for skill in skills)]
    if command == 'list' and len(rest) == 1:
        return ['--agent', '--json', '--user']

    target = _sub_cli(root, skills, command)
    if target is None:
        return []
    return _sub_cli_completions(target, rest)


def _sub_cli(root: Path, skills: list[Skill], command: str) -> Path | None:
    """The script `skill-tree <command>` would hand its arguments to."""
    if command in DELEGATED:
        return root / DELEGATED[command][0]
    by_name = {skill.name: skill for skill in skills}
    skill = by_name.get(command)
    return skill.cli if skill else None


HELP_TIMEOUT_SECONDS = 5
_FLAG = re.compile(r'(?<![\w-])--[a-z][a-z0-9-]*')
_SUBCOMMANDS = re.compile(r'\{([a-z0-9_-]+(?:,[a-z0-9_-]+)*)\}')


def _sub_cli_completions(cli: Path, rest: list[str]) -> list[str]:
    """What a sub-CLI says it accepts, asked rather than duplicated.

    The alternative is a second copy of every skill CLI's flags living in
    this file, which would drift the first time one of them changed. So
    `--help` is the source of truth: run it, scrape the flags (and, at the
    first argument, the sub-command list argparse prints as `{a,b}`). Once
    a sub-command has been typed, ask *it* -- `lint --help` and the CLI's
    own `--help` list different flags.
    """
    text = _help_text([str(cli)])
    subcommands = _subcommands(text)
    typed = [word for word in rest[:-1] if word in subcommands]
    if typed:
        text = _help_text([str(cli), typed[0]])

    candidates = sorted({str(flag) for flag in _FLAG.findall(text)})
    if len(rest) == 1:
        candidates = [*subcommands, *candidates]
    return candidates


def _subcommands(help_text: str) -> list[str]:
    match = _SUBCOMMANDS.search(help_text)
    return str(match.group(1)).split(',') if match else []


def _help_text(command: list[str]) -> str:
    try:
        result = subprocess.run(
            [*command, '--help'],
            capture_output=True,
            text=True,
            check=False,
            timeout=HELP_TIMEOUT_SECONDS,
        )
    except (OSError, subprocess.SubprocessError):
        return ''
    return result.stdout + result.stderr


def cmd_complete(root: Path, args: list[str]) -> int:
    """Shell-completion candidates; see scripts/completions/skill-tree.bash.

    Hidden from help on purpose -- it is a machine interface, and the
    completion script is the only thing that should call it.
    """
    partial = args[-1] if args else ''
    for candidate in _completions(root, args):
        if candidate.startswith(partial):
            print(candidate)
    return 0


def cmd_help(root: Path, _args: list[str]) -> int:
    """Everything this repo can do, on one screen.

    This is what a bare `skill-tree` prints. Keeping track of the whole
    surface is the entire point of the CLI existing, so the default
    invocation shows the commands *and* the skills -- a bare run that
    listed only skills would hide half of what's here.
    """
    skills = find_skills(root)

    print('Usage: skill-tree <command> [args]\n')
    print('Commands:')
    print('  list [--json]     Every skill in this repo, one line each')
    print('       --user       Only user-invocable skills')
    print('       --agent      Only agent-invocable skills')
    print("  show <skill>      A skill's playbook (--raw keeps frontmatter)")
    print('  doctor            Where this checkout is and what it wired up')
    for name, (_, blurb) in DELEGATED.items():
        tag = _dev_mode_flag(root) if name == 'dev' else ''
        print(f'  {name.ljust(16)}  {blurb}{tag}')
    print('  test [args]       Run the test suite')
    print('  run [idea]        Run a flow of skills, Copilot/Claude (--help)')
    print('  help              This screen (also the bare `skill-tree`)')
    print("  --version         This checkout's plugin version")

    with_cli = [skill.name for skill in skills if skill.cli]
    if with_cli:
        print('\nSkill CLIs (skill-tree <name> [args]):')
        print(
            textwrap.fill(
                ', '.join(with_cli),
                initial_indent='  ',
                subsequent_indent='  ',
            ),
        )

    if skills:
        print('\nSkills:')
        _print_skills(skills)
        print("\nFull playbook: skill-tree show <name>   In Claude: '/<name>'")

    print('\nWorkflow (idea → ship):')
    print(
        '  grill-for-planning → [domain-modeling] → [prototype]'
        ' → [codebase-design]',
    )
    print('  → to-spec → to-tickets → implement → two-axis-review')
    print('  ([] = optional; domain-modeling stays live throughout)')
    print('  ├─ handoff           maintain state between sessions')
    print('  └─ verify            shore up done-claims before closing')
    return 0


def _delegate(root: Path, script: str, args: list[str]) -> int:
    return subprocess.run(
        [str(root / script), *args],
        check=False,
    ).returncode


def version(root: Path) -> str:
    """This checkout's plugin version, or `unknown` outside one.

    `--version` has to work with no config and no credentials, so a
    missing or unreadable manifest is an answer rather than a crash.
    """
    manifest = root / '.claude-plugin' / 'plugin.json'
    try:
        return str(json.loads(manifest.read_text())['version'])
    except (OSError, ValueError, KeyError):
        return 'unknown'


def resolve_root(root: Path | None) -> Path:
    if root is not None:
        return root
    override = os.environ.get('SKILL_TREE_ROOT', '')
    if override:
        return Path(override)
    return Path(__file__).resolve().parent.parent


def _leading_flag(root: Path, args: list[str]) -> int | None:
    """Handle a flag that belongs to us, or None to keep dispatching.

    Only a *leading* flag means us. Everything after the command belongs
    to the command -- `skill-tree handoff --help` is the handoff
    CLI's help, not ours, and swallowing it would make delegation a lie.
    """
    if not args:
        return None
    if args[0] in {'-h', '--help'}:
        return cmd_help(root, args[1:])
    # Checked before the leading-flag route to `list` below -- otherwise
    # --version falls through to the skill listing and exits 0, which
    # looks like an answer.
    if args[0] in {'-V', '--version'}:
        print(f'skill-tree {version(root)}')
        return 0
    return None


def main(argv: list[str] | None = None, root: Path | None = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    root = resolve_root(root)

    handled = _leading_flag(root, args)
    if handled is not None:
        return handled

    # Bare `skill-tree` is "what's in here?" -- which means the commands
    # too, not just the skills, so it maps to help rather than list. A
    # leading flag is still a flag for `list` (`skill-tree --json`).
    command, rest = (args[0], args[1:]) if args else ('help', [])
    if command.startswith('-'):
        command, rest = 'list', args

    builtins = {
        'list': cmd_list,
        'show': cmd_show,
        'doctor': cmd_doctor,
        'test': cmd_test,
        'run': cmd_run,
        'help': cmd_help,
        '__complete': cmd_complete,
    }
    if command in builtins:
        return builtins[command](root, rest)

    if command in DELEGATED:
        return _delegate(root, DELEGATED[command][0], rest)

    # Anything else is either a skill's own CLI or a typo.
    skills = {skill.name: skill for skill in find_skills(root)}
    skill = skills.get(command)
    if skill is None:
        print(
            f'skill-tree: unknown command "{command}" (try: skill-tree help)',
            file=sys.stderr,
        )
        return 1
    if skill.cli is None:
        print(
            f'skill-tree: the {command} skill has no CLI -- it is a playbook '
            f'Claude follows. Read it with: skill-tree show {command}',
            file=sys.stderr,
        )
        return 1

    return subprocess.run([str(skill.cli), *rest], check=False).returncode


if __name__ == '__main__':
    sys.exit(main())
