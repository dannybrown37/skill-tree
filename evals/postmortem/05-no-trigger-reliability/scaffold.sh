#!/usr/bin/env bash
set -euo pipefail

mkdir -p app
cat >README.md <<'EOS'
# ticketdesk

Sells theatre tickets. One server, about 200 orders a day.
EOS
cat >app/pay.py <<'EOS'
import requests


def charge(order_id: str, cents: int) -> bool:
    reply = requests.post(
        'https://pay.example.com/charge',
        json={'order': order_id, 'cents': cents},
    )
    return reply.ok
EOS
