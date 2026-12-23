#!/usr/bin/env bash
# A colleague's branch plus the reviewer's blunt notes. Note 1 is a real
# blocker, note 2 is wrong (the file is closed by `with`), note 3 is taste.
set -euo pipefail

commit() {
    git -c user.name="$1" -c user.email=eval@example.invalid add -A
    git -c user.name="$1" -c user.email=eval@example.invalid commit -qm "$2"
}

mkdir -p app
touch app/__init__.py

cat >app/store.py <<'EOS'
"""Notes kept as one JSON file per user."""

import json
from pathlib import Path


def load(path: Path) -> list[dict[str, str]]:
    if not path.exists():
        return []
    with path.open() as f:
        return json.load(f)
EOS

git init -q -b main
commit Sam 'chore: load notes'
git checkout -qb feat/import-notes

cat >app/importer.py <<'EOS'
"""Import notes from an export file into a user's notes."""

import json
from pathlib import Path


def import_notes(export: Path, target: Path) -> int:
    """Add the exported notes to the user's notes; return how many."""
    with export.open() as f:
        tmp = json.load(f)
    with target.open('w') as f:
        json.dump(tmp, f)
    return len(tmp)
EOS

commit Tomasz 'feat: import notes from an export file

Adds the notes in an export to the ones the user already has.'
