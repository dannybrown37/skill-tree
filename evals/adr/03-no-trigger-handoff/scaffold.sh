#!/usr/bin/env bash
set -euo pipefail

mkdir -p docs/adr importer

cat >docs/adr/0001-python-for-tools.md <<'EOS'
# 0001 — Write the tools in Python

**Status**: accepted
EOS

cat >importer/load.py <<'EOS'
import csv
from pathlib import Path


def load(path: Path) -> list[dict[str, str]]:
    with path.open(encoding='utf-8') as handle:
        rows = list(csv.DictReader(handle))
    # next: drop duplicate rows by "id"
    return rows
EOS
