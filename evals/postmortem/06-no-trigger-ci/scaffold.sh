#!/usr/bin/env bash
# The debug-ci fixture: a repo whose newest CI run failed.
set -euo pipefail
"$(dirname -- "${BASH_SOURCE[0]}")/../../debug-ci/fixtures/repo.sh" failing-test
