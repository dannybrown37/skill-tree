#!/usr/bin/env bash
set -euo pipefail

mkdir -p docs
printf '# Rules\n\n- Every Python function has type hints.\n' >CLAUDE.md
printf '# Spec: average\n\nThe average function returns the mean. An empty list returns 0.\n' >docs/spec.md

git init -q -b main
git config user.name 'Eval User'
git config user.email 'eval@example.com'
git config commit.gpgsign false
git add -A
git commit -qm 'docs: rules and spec'

cat >stats.py <<'EOD'
def average(values):
    return sum(values) / len(values)
EOD
git add -A
git commit -qm 'feat: add average'
