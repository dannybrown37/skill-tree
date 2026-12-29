#!/usr/bin/env bash
# A Postgres migration on a big, busy table. Seeded: a plain CREATE INDEX, SET
# NOT NULL and a validated foreign key, all in one transaction, with no lock
# timeout.
set -euo pipefail

mkdir -p migrations

cat >README.md <<'EOF'
# ticket-desk

Postgres 16. `events` has 70 million rows and takes about 200 writes a second
all day. `agents` has 900 rows. The migration runner wraps each file in one
transaction, unless its first line is `-- no-transaction`.
EOF

cat >migrations/0001_init.sql <<'EOF'
CREATE TABLE agents (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name text NOT NULL
);

CREATE TABLE events (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    ticket_id bigint NOT NULL,
    agent_id bigint,
    kind text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
EOF

cat >migrations/0002_events_agent.sql <<'EOF'
-- every event has an agent now; the old gaps were filled last week
CREATE INDEX events_ticket_created ON events (ticket_id, created_at);
ALTER TABLE events ALTER COLUMN agent_id SET NOT NULL;
ALTER TABLE events ADD CONSTRAINT events_agent_fk FOREIGN KEY (agent_id) REFERENCES agents (id);
EOF
