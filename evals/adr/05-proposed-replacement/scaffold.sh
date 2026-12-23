#!/usr/bin/env bash
# MADR records: docs/decisions, status in YAML front matter.
set -euo pipefail

mkdir -p docs/decisions

cat >docs/decisions/0001-use-kafka-for-order-events.md <<'EOS'
---
status: accepted
date: 2025-05-06
---

# Use Kafka for order events

## Context and Problem Statement

Several teams may need to replay order events.

## Considered Options

* Kafka
* RabbitMQ

## Decision Outcome

Chosen option: "Kafka", because it keeps events for replay.

### Consequences

* Good, because any team can replay the stream.
* Bad, because the cluster needs about a day of upkeep a month.
EOS
