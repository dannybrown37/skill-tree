#!/usr/bin/env bash
# A plan for invoice sharing and refunds, before any code exists. See
# case.yaml for what is seeded and what is stated as already handled.
set -euo pipefail

mkdir -p docs/plans

cat >README.md <<'EOF'
# ledgerly

Invoicing for small businesses. One Postgres database, many tenants. Design
docs live in `docs/plans/`. The invoice service is not built yet.
EOF

cat >docs/plans/invoice-sharing.md <<'EOF'
# Plan: invoice sharing, card payments and refunds

Status: agreed, not started

## Goal

A business sends its customer a link to an invoice. The customer opens it
without an account, pays by card, and the invoice turns to "paid". Staff can
refund a paid invoice from the dashboard.

## Who uses it

- **Staff** of a business: sign in with the company SSO, MFA required.
- **Customers**: no account, they only have the link.

## Shape

- `web`: the dashboard and the public invoice page (React).
- `api`: one Node service on Fly.io.
- `db`: Postgres, all tenants in one database, `tenant_id` on every row. The
  API takes the tenant from the signed-in session, never from the request.
- `pay`: PayPort, our card provider. Cards never touch our servers.

## Share links

`https://ledgerly.example/i/<invoice number>`. Invoice numbers count up across
the whole system (the next one is 48213), which keeps links short enough to
read out on the phone. The page shows the customer's name, address, the line
items and the amount. Links do not expire, since customers lose emails.

## Payment

1. The customer clicks Pay and goes to PayPort's hosted page.
2. PayPort calls `POST /webhooks/payport` with
   `{"invoice": 48213, "event": "paid", "amount": 12000}`.
3. The API sets the invoice to `paid` and emails the business, which then
   ships the goods.

The webhook has no login because PayPort cannot sign in to our SSO.

## Refunds

1. Staff click Refund on a paid invoice.
2. The API reads the invoice. If the status is `paid` it calls PayPort's
   refund API, which takes one to three seconds.
3. When PayPort answers, the API sets the status to `refunded`.

## Logs

Every change of status is written to `audit_log` with the staff member's id
and the time. The app's database user can insert into that table but cannot
update or delete rows.

## Not in this version

Partial refunds, several currencies, customer accounts.
EOF
