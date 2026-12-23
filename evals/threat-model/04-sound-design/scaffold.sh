#!/usr/bin/env bash
# Control: a small design that already answers the usual questions.
set -euo pipefail

mkdir -p docs

cat >docs/export-download.md <<'EOF'
# Plan: download my reading list as CSV

A signed-in user of our book club site asks for a CSV of their own reading
list (book titles, dates, star ratings) and downloads it a minute later.

## Flow

1. `POST /exports` (session cookie: HttpOnly, Secure, SameSite=Lax, plus a
   CSRF token). Takes no parameters: the user id comes from the session.
   Limit: 3 a day per user and one running at a time, enforced with a unique
   index, not a read-then-write check.
2. The API puts the export id on a private queue. Only the API role can send
   and only the worker role can receive.
3. The worker re-reads the export row, loads that user's rows through a
   database role that can read `reading_list` and `exports` and update only
   the status and file-name columns of `exports`, and writes the file to a
   private bucket under a random 128-bit name. It marks the row done or
   failed, which frees the user's running slot. Cells that start with `=`,
   `+`, `-`, `@`, tab or carriage return are prefixed with a quote so
   spreadsheets do not run them. The worker role can put objects in this one
   bucket and nothing else. Lists are capped at 10,000 rows.
4. `GET /exports/:id/file` checks that the export belongs to the session's
   user (404 otherwise) and streams the file with
   `Content-Disposition: attachment` and `Cache-Control: no-store`. There is
   no public or pre-signed link, so nothing to leak or forward.

## Data

- Files are deleted after 24 hours by a bucket lifecycle rule, and at once
  when the account is deleted. The bucket is encrypted, blocks public access
  and is left out of backups.
- `audit_log` gets export id, user id and time for each request and each
  download, kept for 90 days. No titles or ratings are logged. The app can
  only append to it.

## Failure

A job that fails twice is marked failed and goes to a dead-letter queue with
an alert, and the user sees "try again later" with no error details. If the queue is down the
API answers 503 and records nothing.

## Access

Two engineers can reach production, through SSO with hardware keys, and every
console session is logged to a separate account they cannot write to. Deploys
run from the main branch after a second person's review.
EOF
