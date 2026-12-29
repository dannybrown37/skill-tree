#!/usr/bin/env bash
# A small checkout whose payment call has no timeout.
set -euo pipefail

cat >README.md <<'MD'
# tickets

Sells concert tickets. Two instances behind a load balancer, 4 sync workers each.
MD

cat >checkout.py <<'PY'
import os

import requests
from flask import Flask, jsonify, request

app = Flask(__name__)


@app.post("/checkout")
def checkout():
    body = request.get_json()
    response = requests.post(
        os.environ["PAYMENTS_URL"],
        json={"card": body["card_token"], "amount": body["cents"]},
        headers={"Idempotency-Key": body["order_id"]},
    )
    if not response.ok:
        return jsonify(error="payment failed"), 502
    return jsonify(charge_id=response.json()["id"]), 201
PY
