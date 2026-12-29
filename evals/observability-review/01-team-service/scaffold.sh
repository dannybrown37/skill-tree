#!/usr/bin/env bash
# An order API and an invoice worker. Seeded: headers in the log, raw path and
# customer id as metric labels, a worker error with no order and no cause, and
# a request id that stops at the queue. Decoy: the cache error in catalog.py is
# recorded on the request line.
set -euo pipefail

mkdir -p shop deploy

cat >README.md <<'MD'
# orders

Order API for about 900 business customers. Two API instances and one invoice
worker, Postgres, and Redis for the queue and a product cache.

An order is saved, then an invoice job goes on the `invoices` list. The worker
builds the PDF and sends it through the mail provider.

JSON logs from every process go to stdout and are shipped to one searchable
place, kept 30 days. Prometheus scrapes `/metrics` on each API instance.
MD

cat >requirements.txt <<'TXT'
flask==3.1.0
gunicorn==23.0.0
prometheus-client==0.21.1
psycopg[binary,pool]==3.2.3
redis==5.2.1
requests==2.32.3
TXT

cat >deploy/Procfile <<'TXT'
api: gunicorn --bind 127.0.0.1:8000 shop.app:app
worker: python -m shop.worker
TXT

cat >shop/log.py <<'PY'
import json
import logging
import sys
from contextvars import ContextVar

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        line = {
            "time": self.formatTime(record),
            "level": record.levelname,
            "event": record.getMessage(),
            "request_id": request_id.get(),
            **getattr(record, "fields", {}),
        }
        if record.exc_info:
            line["exception"] = self.formatException(record.exc_info)
        return json.dumps(line, default=str)


def setup() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(level=logging.INFO, handlers=[handler])
PY

cat >shop/db.py <<'PY'
import os

from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    os.environ["DATABASE_URL"],
    max_size=8,
    timeout=2,
    kwargs={"connect_timeout": 2, "options": "-c statement_timeout=3000"},
)
PY

cat >shop/catalog.py <<'PY'
import json
import os

import redis
from flask import g

from shop.db import pool

cache = redis.Redis.from_url(os.environ["REDIS_URL"], socket_timeout=0.2)


def product(product_id: int) -> dict | None:
    try:
        hit = cache.get(f"product:{product_id}")
        g.cache = "hit" if hit else "miss"
        if hit:
            return json.loads(hit)
    except redis.RedisError as error:
        g.cache = f"error:{type(error).__name__}"

    with pool.connection() as conn:
        row = conn.execute(
            "SELECT id, name, cents FROM products WHERE id = %s", (product_id,)
        ).fetchone()
    return {"id": row[0], "name": row[1], "cents": row[2]} if row else None
PY

cat >shop/app.py <<'PY'
import json
import logging
import os
import time
import uuid

import redis
from flask import Flask, g, jsonify, request
from prometheus_client import Histogram, make_wsgi_app
from werkzeug.exceptions import HTTPException
from werkzeug.middleware.dispatcher import DispatcherMiddleware

from shop.auth import customer_from_token
from shop.catalog import product
from shop.db import pool
from shop.log import request_id, setup

setup()
log = logging.getLogger("shop.api")
app = Flask(__name__)
app.wsgi_app = DispatcherMiddleware(app.wsgi_app, {"/metrics": make_wsgi_app()})
queue = redis.Redis.from_url(os.environ["REDIS_URL"], socket_timeout=2)

REQUEST_SECONDS = Histogram(
    "http_request_duration_seconds",
    "Time to answer a request",
    ["method", "path", "status", "customer_id"],
)


@app.before_request
def start() -> None:
    g.started = time.monotonic()
    g.cache = None
    g.customer_id = None
    request_id.set(uuid.uuid4().hex)
    g.customer_id = customer_from_token(request.headers.get("Authorization"))
    log.info("request_started", extra={"fields": {"headers": dict(request.headers)}})


@app.after_request
def finish(response):
    seconds = time.monotonic() - g.started
    route = request.url_rule.rule if request.url_rule else "unmatched"
    REQUEST_SECONDS.labels(
        request.method, request.path, response.status_code, g.customer_id
    ).observe(seconds)
    log.info(
        "request_finished",
        extra={
            "fields": {
                "method": request.method,
                "route": route,
                "status": response.status_code,
                "ms": round(seconds * 1000),
                "customer_id": g.customer_id,
                "product_cache": g.cache,
            }
        },
    )
    response.headers["X-Request-Id"] = request_id.get()
    return response


@app.errorhandler(Exception)
def failed(error: Exception):
    if isinstance(error, HTTPException):
        return error
    log.exception("request_failed")
    return jsonify(error="something went wrong", request_id=request_id.get()), 500


@app.get("/products/<int:product_id>")
def show_product(product_id: int):
    found = product(product_id)
    return jsonify(found) if found else (jsonify(error="not found"), 404)


@app.post("/orders")
def create_order():
    if g.customer_id is None:
        return jsonify(error="sign in first"), 401
    body = request.get_json()
    with pool.connection() as conn:
        order_id = conn.execute(
            "INSERT INTO orders (customer_id, product_id) VALUES (%s, %s) RETURNING id",
            (g.customer_id, body["product_id"]),
        ).fetchone()[0]
    queue.rpush("invoices", json.dumps({"order_id": order_id}))
    return jsonify(order_id=order_id), 201
PY

cat >shop/auth.py <<'PY'
from shop.db import pool


def customer_from_token(header: str | None) -> int | None:
    if not header or not header.startswith("Bearer "):
        return None
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT customer_id FROM api_tokens WHERE token_hash = sha256(%s)",
            (header.removeprefix("Bearer ").encode(),),
        ).fetchone()
    return row[0] if row else None
PY

cat >shop/worker.py <<'PY'
import json
import logging
import os

import redis

from shop.invoice import build_pdf, send_mail
from shop.log import setup

setup()
log = logging.getLogger("shop.worker")
queue = redis.Redis.from_url(os.environ["REDIS_URL"])


def main() -> None:
    log.info("worker_started")
    while True:
        _, raw = queue.blpop("invoices")
        job = json.loads(raw)
        try:
            send_mail(job["order_id"], build_pdf(job["order_id"]))
        except Exception:
            log.error("invoice failed")


if __name__ == "__main__":
    main()
PY

cat >shop/invoice.py <<'PY'
import os

import requests

from shop.db import pool


class InvoiceError(Exception):
    pass


def build_pdf(order_id: int) -> bytes:
    with pool.connection() as conn:
        row = conn.execute("SELECT invoice_pdf(%s)", (order_id,)).fetchone()
    if row is None or row[0] is None:
        raise InvoiceError(f"no invoice data for order {order_id}")
    return row[0]


def send_mail(order_id: int, pdf: bytes) -> None:
    response = requests.post(
        os.environ["MAIL_URL"],
        params={"order": order_id},
        data=pdf,
        timeout=(3, 10),
    )
    if not response.ok:
        raise InvoiceError(f"mail provider said {response.status_code}")
PY
