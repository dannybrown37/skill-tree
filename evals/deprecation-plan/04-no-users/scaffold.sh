#!/usr/bin/env bash
# Control: a helper with no callers in a small app that publishes nothing.
set -euo pipefail

mkdir -p app tests docs

cat >README.md <<'MD'
# recipe-box

A recipe site for one household. One Flask app, deployed whole from `main`.
It is not published as a package and has no API. All of its code is in this
repo, and there are no scheduled jobs.
MD

cat >app/__init__.py <<'PY'
PY

cat >app/slug.py <<'PY'
import re


def slug(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
PY

cat >app/legacy_slug.py <<'PY'
def legacy_slug(title: str) -> str:
    return title.lower().replace(" ", "_")
PY

cat >app/main.py <<'PY'
from flask import Flask

from app.slug import slug

app = Flask(__name__)
RECIPES = {slug(title): title for title in ("Plum Cake", "Lentil Soup")}


@app.get("/recipes/<name>")
def recipe(name: str) -> tuple[str, int]:
    title = RECIPES.get(name)
    return (title, 200) if title else ("not found", 404)
PY

cat >tests/test_legacy_slug.py <<'PY'
from app.legacy_slug import legacy_slug


def test_legacy_slug() -> None:
    assert legacy_slug("Plum Cake") == "plum_cake"
PY

cat >tests/test_slug.py <<'PY'
from app.slug import slug


def test_slug() -> None:
    assert slug("Plum Cake!") == "plum-cake"
PY

git init -q -b main
git add -A
git -c user.name=dev -c user.email=dev@example.com commit -q -m "recipe box"
