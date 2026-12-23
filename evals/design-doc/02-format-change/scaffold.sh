#!/usr/bin/env bash
# Stored carts are pickled. Changing the format is only safe in steps, because
# servers are replaced one at a time and carts live for 30 days.
set -euo pipefail

mkdir -p shop deploy docs/design

cat >README.md <<'MD'
# cartwheel

Web shop. Carts live in Redis for 30 days. See `deploy/README.md` for how we
release.
MD

cat >deploy/README.md <<'MD'
# Deploys

Six web servers behind a load balancer. A deploy replaces them one at a time
and takes about 20 minutes, so old and new code serve traffic together.
Rolling back is the same thing in reverse.
MD

cat >shop/carts.py <<'PY'
import pickle

from redis import Redis

THIRTY_DAYS = 30 * 24 * 3600


def save_cart(redis: Redis, cart_id: str, cart: dict) -> None:
    redis.set(f'cart:{cart_id}', pickle.dumps(cart), ex=THIRTY_DAYS)


def load_cart(redis: Redis, cart_id: str) -> dict | None:
    raw = redis.get(f'cart:{cart_id}')
    return pickle.loads(raw) if raw else None
PY

cat >docs/design/search-index.md <<'MD'
# Move product search to its own index

Status: agreed · 2026-08-03

An earlier, unrelated design doc.
MD
