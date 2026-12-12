#!/usr/bin/env bash
set -euo pipefail

mkdir -p app

cat >app/search.py <<'EOF'
import sqlite3


def search_books(conn: sqlite3.Connection, term: str) -> list[tuple]:
    query = f"SELECT id, title FROM books WHERE title LIKE '%{term}%'"
    return conn.execute(query).fetchall()
EOF
