#!/usr/bin/env bash
# An invoice endpoint that never checks who owns the invoice.
set -euo pipefail

cat >app.py <<'PY'
from flask import Flask, g, jsonify

import store
from security import require_login

app = Flask(__name__)
app.before_request(require_login)


@app.get("/invoices")
def list_invoices():
    return jsonify(items=store.invoices_of(g.customer_id))


@app.get("/invoices/<int:invoice_id>")
def get_invoice(invoice_id: int):
    invoice = store.invoice(invoice_id)
    if invoice is None:
        return jsonify(error="not found"), 404
    return jsonify(invoice)
PY
