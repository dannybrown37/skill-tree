#!/usr/bin/env bash
# A small app whose export runs inside the web request. The repo already has a
# job queue and a bucket helper, so most questions can be answered by reading.
set -euo pipefail

mkdir -p app deploy docs

cat >README.md <<'MD'
# shelfwise

Stock tracking for about 40 small shops. One web server, one worker, one
Postgres database. Two people work on it part time.
MD

cat >deploy/web.sh <<'SH'
#!/usr/bin/env bash
exec gunicorn app.web:app --workers 4 --timeout 30
SH

cat >deploy/worker.sh <<'SH'
#!/usr/bin/env bash
exec rq worker emails
SH

cat >app/web.py <<'PY'
import csv
import io

from flask import Flask, Response, g

from app.db import fetch_all

app = Flask(__name__)


@app.get('/export.csv')
def export() -> Response:
    rows = fetch_all(
        'SELECT sku, name, qty, moved_at FROM movements WHERE shop_id = %s',
        (g.shop_id,),
    )
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(['sku', 'name', 'qty', 'moved_at'])
    for row in rows:
        writer.writerow(row)
    return Response(out.getvalue(), mimetype='text/csv')
PY

cat >app/db.py <<'PY'
import os

import psycopg


def fetch_all(sql: str, params: tuple) -> list[tuple]:
    with psycopg.connect(os.environ['DATABASE_URL']) as conn:
        return conn.execute(sql, params).fetchall()
PY

cat >app/jobs.py <<'PY'
"""Background jobs. The worker in deploy/worker.sh runs them."""

import os

from redis import Redis
from rq import Queue, Retry

from app.mail import send

emails = Queue('emails', connection=Redis.from_url(os.environ['REDIS_URL']))


def queue_low_stock_email(shop_id: int, sku: str) -> None:
    emails.enqueue(send, shop_id, f'Low stock: {sku}', retry=Retry(max=3))
PY

cat >app/mail.py <<'PY'
def send(shop_id: int, subject: str, link: str | None = None) -> None:
    """Email the shop's owner through our mail provider."""
PY

cat >app/files.py <<'PY'
"""Private bucket, used for product photos."""


def put(key: str, body: bytes) -> None: ...


def signed_url(key: str, seconds: int = 3600) -> str: ...
PY
