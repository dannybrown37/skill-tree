"""The break script runs in a throwaway copy, or it does not run at all."""

import os
import subprocess
from pathlib import Path

import pytest

WRAPPER = Path(__file__).parent / 'test-quality-review'

EXIT_OK = 0
EXIT_USAGE = 2
EXIT_NO_COPY = 3
EXIT_REPO_CHANGED = 4


def run(
    script: str,
    *args: str,
    cwd: Path,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(WRAPPER), *args],
        input=script,
        capture_output=True,
        text=True,
        check=False,
        cwd=cwd,
        env={**os.environ, **(env or {})},
    )


def git(*args: str, cwd: Path) -> None:
    subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True)


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    root = tmp_path / 'my repo'
    (root / 'src').mkdir(parents=True)
    (root / 'src' / 'fees.py').write_text('LIMIT = 5000\n')
    (root / 'gone.txt').write_text('deleted later\n')
    (root / '.gitignore').write_text('.env\nnode_modules\n')
    git('init', '-q', cwd=root)
    git('add', '.', cwd=root)
    (root / 'gone.txt').unlink()
    (root / 'new file.txt').write_text('untracked\n')
    (root / '.env').write_text('SECRET=1\n')
    (root / 'node_modules').mkdir()
    (root / 'node_modules' / 'dep.js').write_text('x\n')
    return root


def test_breaks_the_copy_and_not_the_repo(repo: Path) -> None:
    result = run('echo "LIMIT = 1" > src/fees.py; cat src/fees.py', cwd=repo)

    assert result.returncode == EXIT_OK
    assert 'LIMIT = 1' in result.stdout
    assert (repo / 'src' / 'fees.py').read_text() == 'LIMIT = 5000\n'


def test_copies_uncommitted_files_and_leaves_ignored_ones(repo: Path) -> None:
    listed = run('ls -A', cwd=repo).stdout.splitlines()

    assert 'new file.txt' in listed
    assert not {'.env', 'node_modules', 'gone.txt', '.git'} & set(listed)


def test_nested_repo_secrets_are_not_copied(repo: Path) -> None:
    nested = repo / 'sub'
    nested.mkdir()
    (nested / '.gitignore').write_text('.env\n')
    (nested / '.env').write_text('SECRET=2\n')
    git('init', '-q', cwd=nested)

    assert '.env' not in run('find . -name .env', cwd=repo).stdout


def test_copy_is_deleted_afterwards(repo: Path) -> None:
    copy = run('pwd', cwd=repo).stdout.splitlines()[-1]

    assert Path(copy).parent.name.startswith('test-quality.')
    assert not Path(copy).exists()


def test_runs_in_the_matching_subfolder(repo: Path) -> None:
    assert 'fees.py' in run('ls', cwd=repo / 'src').stdout


def test_exit_code_is_the_scripts_own(repo: Path) -> None:
    assert run('exit 7', cwd=repo).returncode == 7


def test_with_copies_an_ignored_folder(repo: Path) -> None:
    result = run(
        'echo broken > node_modules/dep.js; cat node_modules/dep.js',
        '--with',
        'node_modules',
        cwd=repo,
    )

    assert 'broken' in result.stdout
    assert (repo / 'node_modules' / 'dep.js').read_text() == 'x\n'


@pytest.mark.parametrize(
    'path',
    ['.env', '../other', '/etc', 'missing', '.git'],
)
def test_with_refuses_secrets_and_paths_outside(repo: Path, path: str) -> None:
    result = run('echo RAN', '--with', path, cwd=repo)

    assert result.returncode == EXIT_USAGE
    assert 'RAN' not in result.stdout


def test_script_never_runs_when_there_is_no_copy(repo: Path) -> None:
    result = run(
        'echo RAN; echo "LIMIT = 1" > src/fees.py',
        cwd=repo,
        env={'TEST_QUALITY_DIRS': '/nonexistent'},
    )

    assert result.returncode == EXIT_NO_COPY
    assert 'RAN' not in result.stdout
    assert (repo / 'src' / 'fees.py').read_text() == 'LIMIT = 5000\n'


def test_script_never_runs_outside_a_git_repo(tmp_path: Path) -> None:
    result = run('echo RAN', cwd=tmp_path)

    assert result.returncode == EXIT_NO_COPY
    assert 'RAN' not in result.stdout


def test_says_so_when_the_script_reached_the_real_repo(repo: Path) -> None:
    result = run('echo oops >> "$REPO/src/fees.py"', cwd=repo)

    assert result.returncode == EXIT_REPO_CHANGED
    assert 'changed' in result.stderr


def test_python_imports_the_copy_first(repo: Path) -> None:
    result = run('python3 -c "import fees; print(fees.__file__)"', cwd=repo)

    assert '/test-quality.' in result.stdout.splitlines()[-1]


def test_works_when_tmpdir_is_unusable(repo: Path) -> None:
    result = run('mktemp', cwd=repo, env={'TMPDIR': '/nonexistent'})

    assert result.returncode == EXIT_OK


@pytest.mark.parametrize('flag', ['--version', '-V'])
def test_version_works_anywhere(tmp_path: Path, flag: str) -> None:
    result = run('', flag, cwd=tmp_path)

    assert result.returncode == EXIT_OK
    assert result.stdout.startswith('test-quality-review ')


@pytest.mark.parametrize('args', [[], ['--nope'], ['--with']])
def test_bad_use_shows_help(repo: Path, args: list[str]) -> None:
    result = run('', *args, cwd=repo)

    assert result.returncode == EXIT_USAGE
    assert 'usage:' in result.stderr
