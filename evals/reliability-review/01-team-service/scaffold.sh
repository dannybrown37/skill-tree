#!/usr/bin/env bash
# A Flask shop on three instances. Seeded: no timeout on the payment call,
# retries in both payments.py and app.py with a fixed sleep, no idempotency
# key on the charge, and a load balancer check that queries the database.
set -euo pipefail

mkdir -p shop deploy

cat >README.md <<'EOF'
# shop

Checkout for about 4,000 paying customers. Three instances behind HAProxy,
one Postgres. Each instance runs gunicorn with 8 sync workers.
EOF

cat >requirements.txt <<'EOF'
flask==3.1.0
gunicorn==23.0.0
psycopg[binary,pool]==3.2.3
requests==2.32.3
EOF

cat >deploy/haproxy.cfg <<'EOF'
defaults
  mode http
  timeout connect 3s
  timeout client 30s
  timeout server 30s

frontend shop
  bind :80
  default_backend app

backend app
  option httpchk GET /healthz
  default-server check inter 5s fall 2 rise 2
  server app1 10.0.0.11:8000
  server app2 10.0.0.12:8000
  server app3 10.0.0.13:8000
EOF

cat >shop/db.py <<'EOF'
import os

from psycopg_pool import ConnectionPool

pool = ConnectionPool(
    os.environ["DATABASE_URL"],
    min_size=2,
    max_size=8,
    timeout=2,
    kwargs={"connect_timeout": 2, "options": "-c statement_timeout=3000"},
)
EOF

cat >shop/payments.py <<'EOF'
import os
import time

import requests


class PaymentError(Exception):
    pass


def charge(card_token: str, cents: int) -> str:
    for _ in range(5):
        try:
            response = requests.post(
                os.environ["PAYMENTS_URL"],
                json={"card": card_token, "amount": cents},
            )
            response.raise_for_status()
            return response.json()["id"]
        except requests.RequestException:
            time.sleep(1)
    raise PaymentError("charge failed")
EOF

cat >shop/app.py <<'EOF'
from flask import Flask, jsonify, request

from shop.db import pool
from shop.payments import PaymentError, charge

app = Flask(__name__)


@app.get("/healthz")
def healthz():
    with pool.connection() as conn:
        conn.execute("SELECT count(*) FROM orders")
    return "ok"


@app.get("/products")
def products():
    with pool.connection() as conn:
        rows = conn.execute("SELECT id, name, cents FROM products ORDER BY id LIMIT 50")
        return jsonify([{"id": r[0], "name": r[1], "cents": r[2]} for r in rows])


@app.post("/checkout")
def checkout():
    body = request.get_json()
    with pool.connection() as conn:
        row = conn.execute(
            "SELECT cents FROM products WHERE id = %s", (body["product_id"],)
        ).fetchone()
    if row is None:
        return jsonify(error="unknown product"), 404

    for attempt in range(4):
        try:
            charge_id = charge(body["card_token"], row[0])
            break
        except PaymentError:
            if attempt == 3:
                return jsonify(error="payment unavailable"), 502

    with pool.connection() as conn:
        conn.execute(
            "INSERT INTO orders (product_id, charge_id) VALUES (%s, %s)",
            (body["product_id"], charge_id),
        )
    return jsonify(charge_id=charge_id), 201
EOF
