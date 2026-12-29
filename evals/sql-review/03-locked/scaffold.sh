#!/usr/bin/env bash
# Two Python workers on one SQLite file. Seeded: claim_job reads and then
# writes in one deferred transaction, so it fails at once with "database is
# locked" whatever the timeout. The log shows no waiting.
set -euo pipefail

mkdir -p app logs

cat >README.md <<'EOF'
# photo-queue

A web process adds jobs, two worker processes resize photos. All on one
machine, SQLite on its local disk.
EOF

cat >schema.sql <<'EOF'
CREATE TABLE jobs (
    id INTEGER PRIMARY KEY,
    path TEXT NOT NULL,
    state TEXT NOT NULL DEFAULT 'waiting' CHECK (state IN ('waiting', 'running', 'done')),
    worker TEXT
);
CREATE INDEX jobs_waiting ON jobs(id) WHERE state = 'waiting';
EOF

cat >app/db.py <<'EOF'
import sqlite3


def connect(path: str) -> sqlite3.Connection:
    db = sqlite3.connect(path, timeout=30, isolation_level=None)
    db.execute("PRAGMA journal_mode = WAL")
    db.execute("PRAGMA foreign_keys = ON")
    return db
EOF

cat >app/jobs.py <<'EOF'
import sqlite3


def add_job(db: sqlite3.Connection, path: str) -> None:
    db.execute("INSERT INTO jobs (path) VALUES (?)", (path,))


def claim_job(db: sqlite3.Connection, worker: str) -> tuple | None:
    db.execute("BEGIN")
    try:
        job = db.execute(
            "SELECT id, path FROM jobs WHERE state = 'waiting' ORDER BY id LIMIT 1"
        ).fetchone()
        if job:
            db.execute(
                "UPDATE jobs SET state = 'running', worker = ? WHERE id = ?",
                (worker, job[0]),
            )
        db.execute("COMMIT")
        return job
    except Exception:
        db.execute("ROLLBACK")
        raise


def finish_job(db: sqlite3.Connection, job_id: int) -> None:
    db.execute("UPDATE jobs SET state = 'done' WHERE id = ?", (job_id,))
EOF

cat >logs/worker.log <<'EOF'
12:04:17.101 worker-1 claiming
12:04:17.104 worker-1 sqlite3.OperationalError: database is locked
12:04:19.332 worker-2 claiming
12:04:19.334 worker-2 sqlite3.OperationalError: database is locked
EOF
