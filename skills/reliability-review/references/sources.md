# Sources

Read in full in December 2026 unless noted. Quote and link these; re-check a page before relying
on a number from it.

## Google SRE (sre.google)

| Chapter | Used for |
| --- | --- |
| [Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) | SLIs, choosing targets |
| [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) | Golden signals, what deserves a page |
| [Handling Overload](https://sre.google/sre-book/handling-overload/) | Retry budgets, criticality, throttling |
| [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) | Queues, deadlines, shedding, load tests |
| [Data Integrity](https://sre.google/sre-book/data-integrity/) | Soft delete, backup tiers, restore tests |
| [Implementing SLOs](https://sre.google/workbook/implementing-slos/) | First SLOs, error budgets |
| [Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) | Burn rates, low-traffic services |
| [Canarying Releases](https://sre.google/workbook/canarying-releases/) | Canary size, metrics, blue/green |
| [Example Error Budget Policy](https://sre.google/workbook/error-budget-policy/) | What to do when the budget is spent |

## Amazon Builders' Library

The `aws.amazon.com/builders-library/...` links now redirect to AWS Builder Center for most of
these; the text is the same article.

[Timeouts, retries, and backoff with jitter](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/) ·
[Making retries safe with idempotent APIs](https://aws.amazon.com/builders-library/making-retries-safe-with-idempotent-APIs/) ·
[Using load shedding to avoid overload](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/) ·
[Implementing health checks](https://aws.amazon.com/builders-library/implementing-health-checks/) ·
[Avoiding fallback in distributed systems](https://aws.amazon.com/builders-library/avoiding-fallback-in-distributed-systems/) ·
[Avoiding insurmountable queue backlogs](https://aws.amazon.com/builders-library/avoiding-insurmountable-queue-backlogs/) ·
[Ensuring rollback safety during deployments](https://aws.amazon.com/builders-library/ensuring-rollback-safety-during-deployments/)

Their graphs and diagrams are images and were not read.

## AWS Well-Architected, Reliability Pillar

The separate pillar whitepaper is marked "for historical reference only". Cite the live
[Framework pages](https://docs.aws.amazon.com/wellarchitected/latest/framework/reliability.html)
(`rel05-bp03.html`), not the old `reliability-pillar/rel_...` ones.

Read: REL04-BP04, REL05-BP01 to BP05 and BP07, REL06-BP03, REL08-BP01 and BP05, REL09-BP01 to
BP04, REL11-BP01 and BP05, REL13-BP01,
[trade-offs](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-understanding-tradeoffs.html)
and [availability and recovery objectives](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-availability-and-recovery-objectives.html).
Read in part: REL09-BP05, REL12-BP04. Not read: the rest of the pillar (quotas, networking,
multi-zone and multi-region recovery, disaster recovery strategies). Don't cite those from memory.

## Reference facts

Client defaults and database behaviour come from the projects' own docs, linked where they are
used: Requests, HTTPX, Python, undici, PostgreSQL, SQLite, Stripe. Only the linked sections were
read.
