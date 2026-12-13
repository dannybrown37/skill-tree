#!/usr/bin/env bash
# A plan whose problems are privacy by design rather than break-ins.
set -euo pipefail

mkdir -p docs

cat >docs/desk-sensors.md <<'EOF'
# Desk sensors: plan

Facilities wants to know which desks are used, to decide how much office
space to rent next year.

## How it works

1. A sensor under each desk reports "occupied" or "free" every minute over the
   building's private network, with a client certificate per sensor.
2. The collector joins the desk id with the seating plan and stores
   `employee_email, desk_id, occupied, minute` in Postgres. The disk is
   encrypted and only the collector and the dashboard can connect.
3. The dashboard (SSO, MFA) shows facilities a heat map per floor.
4. Managers get an anonymous chart of their own team: hours at the desk per
   day, as a team average. Teams are 2 to 40 people.
5. A nightly export sends the table to ChartNest, a free analytics service
   paid for by ads, over HTTPS. ChartNest draws the yearly trend graph for the
   board.

## Data

We keep every row. Storage is cheap and we may want it later.

## Rollout

Sensors go in over a weekend. No announcement is planned, so that people do
not change their habits during the first month of measuring.
EOF
