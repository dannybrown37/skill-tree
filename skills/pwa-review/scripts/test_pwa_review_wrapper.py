"""The wrapper is a real executable the dispatcher can find and run."""

import subprocess
from pathlib import Path

WRAPPER = Path(__file__).parent / 'pwa-review'

EXIT_OK = 0
EXIT_FINDINGS = 1
EXIT_UNUSABLE = 2


def run(
    *args: str,
    cwd: Path | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [str(WRAPPER), *args],
        capture_output=True,
        text=True,
        check=False,
        cwd=cwd,
    )


def test_wrapper_is_executable() -> None:
    assert WRAPPER.stat().st_mode & 0o111


def test_version_exits_zero_with_no_config(tmp_path: Path) -> None:
    result = run('--version', cwd=tmp_path)

    assert result.returncode == EXIT_OK
    assert result.stdout.startswith('pwa-review ')


def test_no_arguments_scans_the_current_directory(tmp_path: Path) -> None:
    (tmp_path / 'sw.js').write_text(
        'self.addEventListener("install", (e) => {\n'
        '  e.waitUntil(self.skipWaiting());\n'
        '});\n',
    )

    result = run(cwd=tmp_path)

    assert result.returncode == EXIT_FINDINGS
    assert 'sw.js:2' in result.stdout


def test_missing_path_exits_unusable(tmp_path: Path) -> None:
    result = run(str(tmp_path / 'nope'))

    assert result.returncode == EXIT_UNUSABLE
    assert 'pwa-review:' in result.stderr
