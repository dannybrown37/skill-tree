# Monitoring, alerts, SLOs

Sources:
SRE Book, [Service Level Objectives](https://sre.google/sre-book/service-level-objectives/) and
[Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) ·
SRE Workbook, [Implementing SLOs](https://sre.google/workbook/implementing-slos/),
[Alerting on SLOs](https://sre.google/workbook/alerting-on-slos/) and the
[example error budget policy](https://sre.google/workbook/error-budget-policy/) ·
AWS Reliability Pillar [REL06-BP03](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel06-bp03.html),
[REL11-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel11-bp01.html).

## First: would anyone know?

Ask this for each failure in the table. "A user tells us" is an answer for a side project and
a finding for anything else.

- **Something outside checks it.** A process can't report its own death. A free uptime monitor
  hitting one real page is a legitimate first measurement: the Workbook suggests a remote HTTP
  check when there are no logs or metrics
  ([implementing SLOs](https://sre.google/workbook/implementing-slos/#choosing-an-appropriate-time-window)).
- **Jobs report success, not only failure.** A cron job that never started sends no error. Alert
  when the success signal is missing (a "dead man's switch"), as the SRE Book does for recovery
  jobs: alert when a process
  ["fails to provide a heartbeat indication of its success"](https://sre.google/sre-book/data-integrity/).
- **Swallowed errors**: `catch {}`, `except Exception: pass`, `.catch(() => [])`, unhandled
  promise rejections. Each turns an outage into a wrong answer.
- **The alert path works without the thing it watches.** An alert sent through the app's own
  server, queue or expired token is silent exactly when needed. AWS says to keep monitoring apart
  from the failure it detects
  ([REL11-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel11-bp01.html)).
- **Things that expire**: certificates, domains, OAuth refresh tokens, API keys, free tiers. The
  date is known; warn before it.

## What to measure

- The four golden signals: **latency, traffic, errors, saturation**
  ([SRE Book](https://sre.google/sre-book/monitoring-distributed-systems/)). On one box,
  saturation is usually disk and memory.
- **Errors include wrong answers**: a 200 with the wrong content is a failed request (same
  chapter).
- **Percentiles, not averages.** At an average of 100 ms, 1% of requests can still take 5 s
  (same chapter).
- **Keep failed-request latency separate.** Fast 500s make the graph look good (same chapter).
- **Batch work: freshness and coverage**, not uptime: how old is the data, and how much of the
  input was processed
  ([Workbook, table 2-1](https://sre.google/workbook/implementing-slos/#a-worked-example)).
- Log a request or job id through every step, so one failure can be followed. For log content, labels
  and traces, use `skill-tree:observability-review`.

## Alerts worth waking up for

Test each existing alert, and each one you propose, against the SRE Book's questions
([monitoring](https://sre.google/sre-book/monitoring-distributed-systems/)):

- Is it urgent, does someone need to act, and can users feel it, now or very soon?
- Will I ever ignore it because it's harmless? Then change it or delete it.
- Can the response be a script? Then automate it; "if a page merely merits a robotic response,
  it shouldn't be a page".

Alert on **symptoms** (checkout fails), keep **causes** (CPU at 90%) on a dashboard, apart from
certain, imminent ones such as "disk full in 4 hours". Alert email that nobody reads is not an
alert (same chapter).

## SLOs

An SLO is a target for something users care about, measured as good events ÷ all events. The
error budget is what's left: 99.9% of 3 million requests allows 3,000 failures
([Workbook](https://sre.google/workbook/implementing-slos/)).

- **Never 100%.** It's unreachable, users can't tell, and it forbids change, the main cause of
  outages (same chapter).
- **Few, and from the user's side.** Five SLI types or fewer (same chapter). One availability
  and one latency target is a good first set.
- **Start loose and tighten**
  ([SRE Book](https://sre.google/sre-book/service-level-objectives/)). Current performance can
  seed the first number but shouldn't set the goal.
- **It must change a decision.** Write down what happens when the budget is spent, such as
  reliability work before features
  ([example policy](https://sre.google/workbook/error-budget-policy/)). Without that it's a chart.
- **A target above a hard dependency's is fiction.** Hard dependencies multiply: three at 99.99%
  give 99.97%
  ([availability](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel-availability-and-recovery-objectives.html)).

| Size | Enough |
| --- | --- |
| Personal | One outside check, one "job didn't finish" alert, one "disk filling" alert, sent to a phone. One sentence for the target: "down for an evening is fine, losing data is not" |
| Team | One or two SLOs over a rolling four weeks; page on fast burn, ticket on slow burn |
| Fleet | The multiwindow burn-rate alerts below, the same for every service |

Burn-rate starting points for a 99.9% SLO over 30 days
([Workbook, table 5-8](https://sre.google/workbook/alerting-on-slos/)):

| Action | Long window | Short window | Burn rate | Budget spent |
| --- | --- | --- | --- | --- |
| Page | 1 h | 5 min | 14.4 | 2% |
| Page | 6 h | 30 min | 6 | 5% |
| Ticket | 3 days | 6 h | 1 | 10% |

**Low traffic breaks these.** At 10 requests an hour, one failure is a 10% error rate: a 100x burn
on a 99.9% SLO, so it pages at once. (The Workbook prints 1,000x, but its own "13.9% of the 30-day
error budget" only fits 100x.) Use synthetic requests, group small services, or lower the target
([low-traffic services](https://sre.google/workbook/alerting-on-slos/)). Most small apps are here:
don't recommend burn-rate alerts to them.

## Prove it

- Stop the app on a test copy: the alert reaches a person, and note how long it took.
- Make the job throw, then stop it from starting at all: both raise the alert.
