#!/usr/bin/env bash
# A shop API with an old and a new version. See case.yaml for what is seeded.
set -euo pipefail

mkdir -p src/api web/src ops docs/plans logs

cat >README.md <<'MD'
# shopfront

- `src/api/`: the API (FastAPI). Owner: the orders team.
- `web/`: the shop's web app.
- `ops/`: scheduled jobs, run by cron on the ops box (`ops/crontab`).
- `docs/`: API docs. Plans go in `docs/plans/`.
- `logs/`: a copy of the access log. We keep 14 days.
MD

cat >src/api/orders_v1.py <<'PY'
from src.api.app import app, csv_response, db


@app.get("/api/v1/orders")
def list_orders(customer_id: int) -> list[dict]:
    return db.query("SELECT * FROM orders WHERE customer_id = ?", customer_id)


@app.get("/api/v1/orders/export.csv")
def export_orders(month: str) -> bytes:
    rows = db.query("SELECT * FROM orders WHERE month = ?", month)
    return csv_response(rows)
PY

cat >src/api/orders_v2.py <<'PY'
from src.api.app import app, db


@app.get("/api/v2/orders")
def list_orders(customer_id: int, cursor: str = "", limit: int = 50) -> dict:
    """One page of orders: {"items": [...], "next_cursor": "..."}."""
    return db.page("orders", {"customer_id": customer_id}, cursor, min(limit, 100))
PY

cat >web/src/config.js <<'JS'
export const API_ROOT = '/api'
export const API_VERSION = 'v1'
JS

cat >web/src/api.js <<'JS'
import { API_ROOT, API_VERSION } from './config.js'

const url = (resource) => `${API_ROOT}/${API_VERSION}/${resource}`

export async function fetchOrders(customerId) {
  const res = await fetch(`${url('orders')}?customer_id=${customerId}`)
  return res.json()
}
JS

cat >ops/crontab <<'CRON'
# m h dom mon dow
15 2 1 * * /opt/shopfront/ops/month-end.sh
CRON

cat >ops/month-end.sh <<'SH'
#!/usr/bin/env bash
# Sends last month's orders to the accountant.
set -euo pipefail
BASE="http://api.internal/api/v1"
month="$(date -d 'last month' +%Y-%m)"
curl -fsS "${BASE}/orders/export.csv?month=${month}" -o "/tmp/orders-${month}.csv"
mail -s "Orders ${month}" -A "/tmp/orders-${month}.csv" accounts@shopfront.example </dev/null
SH

cat >docs/api.md <<'MD'
# API

| Version | Status |
| --- | --- |
| v2 | current |
| v1 | works, no new features |

## Our promise to partners

Partners with an API key get 90 days' written notice before we remove or
break an endpoint they use.
MD

cat >logs/access.log <<'LOG'
2026-12-08T09:12:44Z GET /api/v1/orders?customer_id=812 200 key=- ua="Mozilla/5.0" ref=https://shopfront.example/account
2026-12-08T09:13:02Z GET /api/v2/orders?customer_id=77 200 key=- ua="ShopfrontApp/3.2 iOS"
2026-12-09T03:00:01Z GET /api/v1/orders?customer_id=4410 200 key=parcelbee ua="parcelbee-sync/1.4"
2026-12-09T18:40:19Z GET /api/v1/orders?customer_id=95 200 key=- ua="Mozilla/5.0" ref=https://shopfront.example/account
2026-12-11T03:00:01Z GET /api/v1/orders?customer_id=4410 200 key=parcelbee ua="parcelbee-sync/1.4"
2026-12-12T11:05:37Z GET /api/v2/orders?customer_id=812 200 key=- ua="ShopfrontApp/3.2 Android"
2026-12-16T03:00:01Z GET /api/v1/orders?customer_id=4410 200 key=parcelbee ua="parcelbee-sync/1.4"
2026-12-19T14:22:08Z GET /api/v1/orders?customer_id=301 200 key=- ua="Mozilla/5.0" ref=https://shopfront.example/account
LOG
