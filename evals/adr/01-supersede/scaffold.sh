#!/usr/bin/env bash
# A repo with three ADRs in its own house format (a "Deciders" line, "Trade-offs"
# instead of "Consequences"). 0002 is the one the prompt reverses.
set -euo pipefail

mkdir -p docs/adr app

cat >README.md <<'EOS'
# parcelbox

Tracks parcels for a small courier. One Flask app, one Postgres 16 database.
Decisions are in `docs/adr/`.
EOS

cat >docs/adr/0001-one-flask-app.md <<'EOS'
# 0001 — Keep everything in one Flask app

**Status**: accepted

**Date**: 2025-02-03

**Deciders**: backend team

## Context

Two developers, one product, one release a week.

## Options considered

- **One app** (chosen): one thing to deploy.
- **Separate tracking service**: more to run than two people can look after.

## Decision

We will keep tracking, billing and the admin pages in one Flask app.

## Trade-offs

- Good: one deploy, one log.
- Bad: a slow report can slow the tracking page.
EOS

cat >docs/adr/0002-redis-for-background-jobs.md <<'EOS'
# 0002 — Use Redis for background jobs

**Status**: accepted

**Date**: 2025-02-10

**Deciders**: backend team

## Context

Label printing and customer emails must not block the web request. We expect
up to 500 jobs a second once the big retailers join.

## Options considered

- **Redis with RQ** (chosen): fast, and well known to the team.
- **A Postgres table**: simpler to run, but we did not trust it at 500 jobs a second.

## Decision

We will queue background jobs in Redis with RQ, because of the expected load.

## Trade-offs

- Good: plenty of headroom.
- Bad: a second data store to run, back up and monitor.
EOS

cat >docs/adr/0003-server-rendered-pages.md <<'EOS'
# 0003 — Render pages on the server

**Status**: accepted

**Date**: 2025-04-22

**Deciders**: backend team

## Context

The admin pages are forms and tables. Nobody on the team writes front-end code full time.

## Options considered

- **Jinja templates** (chosen): nothing new to learn.
- **React**: a build step and a second language for forms and tables.

## Decision

We will render pages with Jinja on the server.

## Trade-offs

- Good: no front-end build.
- Bad: live updates need a page refresh.
EOS

cat >app/jobs.py <<'EOS'
from redis import Redis
from rq import Queue

queue = Queue('default', connection=Redis.from_url('redis://localhost:6379/0'))


def enqueue_label(parcel_id: int) -> None:
    queue.enqueue('app.labels.print_label', parcel_id)
EOS
