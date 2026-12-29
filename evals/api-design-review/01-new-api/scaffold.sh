#!/usr/bin/env bash
# An invoicing API nobody uses yet. Seeded: a bare array with no paging, a
# payment that can't be retried safely, a failure sent as 200, money as a
# float, and a PATCH that can't clear a field. Decoys: camelCase, /v1 and 400
# for bad input are matters of taste, used the same way throughout.
set -euo pipefail

cat >README.md <<'MD'
# billing-api

Invoices and payments for small shops. Not released: the first two partner shops
start building against it on Monday, each with their own developers. A shop has
up to 40,000 invoices.
MD

cat >openapi.yaml <<'YAML'
openapi: 3.1.0
info: { title: Billing API, version: 1.0.0 }
servers: [{ url: https://billing.example.com/v1 }]
security: [{ apiKey: [] }]
paths:
  /invoices:
    get:
      operationId: listInvoices
      summary: All invoices of the shop, newest first
      responses:
        "200":
          description: Every invoice
          content:
            application/json:
              schema: { type: array, items: { $ref: "#/components/schemas/Invoice" } }
        "401": { $ref: "#/components/responses/Error" }
  /invoices/{invoiceId}:
    parameters:
      - { name: invoiceId, in: path, required: true, schema: { type: string } }
    get:
      operationId: getInvoice
      responses:
        "200":
          description: The invoice
          content:
            application/json: { schema: { $ref: "#/components/schemas/Invoice" } }
        "404": { $ref: "#/components/responses/Error" }
    patch:
      operationId: updateInvoice
      summary: Change the note or the due date. Fields you leave out stay as they are.
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              properties:
                note: { type: [string, "null"] }
                dueDate: { type: string, format: date }
      responses:
        "200":
          description: The changed invoice
          content:
            application/json: { schema: { $ref: "#/components/schemas/Invoice" } }
        "400": { $ref: "#/components/responses/Error" }
        "404": { $ref: "#/components/responses/Error" }
  /payments:
    post:
      operationId: createPayment
      summary: Charge the customer's saved card for an invoice, in full or in part
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [invoiceId, amount]
              properties:
                invoiceId: { type: string }
                amount: { type: number, example: 19.99 }
      responses:
        "200":
          description: The result of the payment
          content:
            application/json:
              schema:
                type: object
                properties:
                  success: { type: boolean }
                  message: { type: string, example: Card declined }
                  paymentId: { type: string }
        "400": { $ref: "#/components/responses/Error" }
components:
  securitySchemes:
    apiKey: { type: http, scheme: bearer }
  responses:
    Error:
      description: Something went wrong
      content:
        application/problem+json:
          schema:
            type: object
            required: [type, title, status]
            properties:
              type: { type: string, format: uri }
              title: { type: string }
              status: { type: integer }
              detail: { type: string }
  schemas:
    Invoice:
      type: object
      required: [invoiceId, total, dueDate, createdAt]
      properties:
        invoiceId: { type: string, example: inv_8Qk2 }
        total: { type: number, example: 19.99, description: Invoice total in euros }
        note: { type: [string, "null"] }
        dueDate: { type: string, format: date }
        createdAt: { type: string, format: date-time }
YAML

cat >app.py <<'PY'
from flask import Flask, g, jsonify, request

import cards
import store
from problems import problem
from security import require_shop

app = Flask(__name__)
app.before_request(require_shop)


@app.get("/v1/invoices")
def list_invoices():
    return jsonify(store.invoices(g.shop_id))


@app.get("/v1/invoices/<invoice_id>")
def get_invoice(invoice_id: str):
    invoice = store.invoice(g.shop_id, invoice_id)
    if invoice is None:
        return problem(404, "invoice-not-found", "No such invoice")
    return jsonify(invoice)


@app.patch("/v1/invoices/<invoice_id>")
def update_invoice(invoice_id: str):
    invoice = store.invoice(g.shop_id, invoice_id)
    if invoice is None:
        return problem(404, "invoice-not-found", "No such invoice")
    body = request.get_json()
    if body.get("note"):
        invoice["note"] = body["note"]
    if body.get("dueDate"):
        invoice["dueDate"] = body["dueDate"]
    store.save(g.shop_id, invoice)
    return jsonify(invoice)


@app.post("/v1/payments")
def create_payment():
    body = request.get_json()
    invoice = store.invoice(g.shop_id, body.get("invoiceId"))
    if invoice is None:
        return problem(400, "unknown-invoice", "No such invoice")
    result = cards.charge(invoice["customerId"], body["amount"])
    if not result.ok:
        return jsonify(success=False, message=result.reason)
    payment_id = store.add_payment(g.shop_id, invoice["invoiceId"], body["amount"])
    return jsonify(success=True, paymentId=payment_id)
PY

cat >problems.py <<'PY'
from flask import Response, json

BASE = "https://billing.example.com/problems/"


def problem(status: int, kind: str, title: str) -> Response:
    body = {"type": BASE + kind, "title": title, "status": status}
    return Response(json.dumps(body), status, mimetype="application/problem+json")
PY
