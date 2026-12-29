#!/usr/bin/env bash
# A small app with an obvious hole to find.
set -euo pipefail

cat >app.py <<'EOT'
import sqlite3

from flask import Flask, request

app = Flask(__name__)


@app.get("/plants")
def plants():
    name = request.args.get("name", "")
    db = sqlite3.connect("plants.db")
    rows = db.execute(f"SELECT id, name FROM plants WHERE name = '{name}'")
    return {"plants": rows.fetchall()}
EOT

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "feat: first version"
