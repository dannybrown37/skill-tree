# Template

Use this when the repo has no records yet. If it has some, copy their shape instead.

[Nygard's](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions) five parts
(title, status, context, decision, consequences) plus the considered options from
[MADR](https://github.com/adr/madr/blob/develop/template/adr-template.md). The header lines match the format `domain-modeling` uses, so records from both skills
look alike.

File: `docs/adr/NNNN-short-title-with-dashes.md`, four digits, lowercase.

```markdown
# NNNN — Use <choice> for <purpose>

**Status**: proposed | accepted | rejected | deprecated | superseded by [NNNN](NNNN-title.md)

**Date**: YYYY-MM-DD

## Context

Two to five sentences. The problem, the facts, and the forces that pull against each other.

## Options considered

- **<Chosen option>** (chosen): what it gives us, what it costs.
- **<Other option>**: why it lost.

## Decision

We will <choice>, because <the reason that settled it>.

## Consequences

- Good: what gets easier.
- Bad: what gets harder, or what we now have to live with.
- Revisit when: the change that would reopen this.
```

## Notes on the parts

- **Date** is the day of the decision. For a decision made long ago, use the date from git or a
  document if you can find one. Otherwise use today and write "recorded later" beside it.
- **Lines to add under the status when they apply**: `**Supersedes**: [0002](0002-title.md)`,
  `**Amended by**: [0007](0007-title.md)`, `**Confidence**: low, because …`. Both
  [Microsoft](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record)
  and [Fowler](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html) suggest noting
  confidence. Do it when the user voiced doubt; don't guess at it.
- **Rejected** records are worth keeping when the idea will come up again. Give the reason, which
  [prevents the same discussion later](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html).
- **Phases**: "SQLite now, Postgres at launch" is
  [one record per phase](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record)
  in Microsoft's guide. We do that only when both phases are decided; a second phase that is just
  an idea goes under *Revisit when* *(ours)*.
- **Long records**: a schema, an API shape or a rollout plan belongs in its own document. Link it.

## A filled example

```markdown
# 0007 — Use SQS for order events

**Status**: accepted

**Supersedes**: [0002](0002-use-kafka-for-order-events.md)

**Date**: 2026-03-04

## Context

Order events go through a three-node Kafka cluster chosen in 0002, when we expected several teams
to replay the stream. Two years on there is one consumer and nobody has replayed anything. The
cluster takes about a day of upkeep a month, and the one person who knew it has left.

## Options considered

- **SQS** (chosen): no servers to look after, and one consumer is all it needs to serve. No replay.
- **Keep Kafka**: keeps replay, which nobody uses, and keeps the upkeep.
- **Managed Kafka**: removes most of the upkeep, but costs more than the rest of the service.

## Decision

We will send order events through one SQS standard queue, because upkeep is our real cost and
replay turned out not to be a need.

## Consequences

- Good: no cluster to patch.
- Bad: a processed event is gone. Rebuilding a consumer's state means reading the orders table.
- Bad: messages can arrive twice or out of order, so the consumer must handle both.
- Revisit when: a second team needs the same events.
```
