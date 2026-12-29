# Metrics

Sources: SRE Book, [Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) ·
SRE Workbook, [Monitoring](https://sre.google/workbook/monitoring/) ·
Prometheus: [instrumentation](https://prometheus.io/docs/practices/instrumentation/),
[naming](https://prometheus.io/docs/practices/naming/),
[histograms](https://prometheus.io/docs/practices/histograms/) ·
OpenTelemetry (OTel): [HTTP metrics](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/).

## First: which question?

Logs explain **one** case; metrics show **how many, how fast, since when**. The Workbook's teams
alert and draw from metrics, and
[use logs to find the root cause](https://sre.google/workbook/monitoring/#sources-of-monitoring-data).
A small app can count from its logs and needs no metrics server *(ours)*.

[Each metric should serve a purpose](https://sre.google/workbook/monitoring/#implementing-purposeful-metrics):
one that no dashboard shows and no alert uses
[can go](https://sre.google/sre-book/monitoring-distributed-systems/#as-simple-as-possible-no-simpler-lqskHx).

| Kind of work | Measure first |
| --- | --- |
| Requests | [Latency, traffic, errors, saturation](https://sre.google/sre-book/monitoring-distributed-systems/#xref_monitoring_golden-signals) |
| Queue or pipeline | [Items in, in progress, out, and the last time one was processed](https://prometheus.io/docs/practices/instrumentation/#offline-processing); also the age of the oldest *(ours)* |
| Scheduled job | [Last time it succeeded](https://prometheus.io/docs/practices/instrumentation/#batch-jobs), how long, how many records |
| Each dependency | [Latency and response codes, seen from your side](https://sre.google/workbook/monitoring/#dependencies) |
| Changes | [The running version and config](https://sre.google/workbook/monitoring/#intended-changes) |

## Type

| Value | Type | Common mistake |
| --- | --- | --- |
| Only goes up: requests, errors, bytes | Counter | A gauge set to a count, which loses what happened between reads |
| Goes up and down: queue length, memory | Gauge | [`rate()` of a gauge](https://prometheus.io/docs/practices/instrumentation/#counter-vs-gauge-summary-vs-histogram) |
| Spread of values: latency, size | Histogram | A gauge or an average |
| When something last happened | Gauge holding a Unix time | ["Seconds since", which freezes if the updater dies](https://prometheus.io/docs/practices/instrumentation/#timestamps-not-time-since) |

- **Count attempts as well as failures**, or there is no failure rate.
- **Start known series at 0**: one that appears only with the first error
  [is hard to work with](https://prometheus.io/docs/practices/instrumentation/#avoid-missing-metrics).

## Labels that explode

**Every combination of label values is a new time series**, with its own memory and disk cost. So
[never use unbounded values: user ids, email addresses](https://prometheus.io/docs/practices/naming/#labels).

Do the sum for each metric: multiply the possible values of all labels, then by instances, then by
buckets for a classic histogram. 50 routes × 5 methods × 10 statuses × 12 buckets = 30,000 series
per instance.

- Prometheus's guide: [stay under 10 for most metrics; over 100, or able to grow there, look for
  another way](https://prometheus.io/docs/practices/instrumentation/#do-not-overuse-labels). Those
  are rules of thumb. The hard question is **"who controls the values?"** If the answer is users,
  callers or data, it has no limit.
- **Hidden ones**: the raw URL path (404 scans add a new one each time), error message text, SQL
  text, user agent, tenant, build hash, session id.
- **Fix**: the route template (`/users/:id`,
  [never the path instead](https://opentelemetry.io/docs/specs/semconv/http/http-metrics/)), an
  error class for the message, `other` for the unmatched. Put the id in the **log line**; ids with
  millions of values [belong in logs](https://sre.google/workbook/monitoring/#sources-of-monitoring-data).
- OTel SDKs fold extra series into one overflow series at a
  [limit, 2,000 by default](https://opentelemetry.io/docs/specs/otel/metrics/sdk/#cardinality-limits).
  That saves memory, but the data is then wrong without a sound.

## Averages hide the slow ones

At a 100 ms average, [1% of requests can take 5 seconds](https://sre.google/sre-book/monitoring-distributed-systems/#worrying-about-your-tail-or-instrumentation-and-performance-Yms9Ck).

- Record a **histogram**. Prometheus now says to
  [use native histograms if you can](https://prometheus.io/docs/practices/histograms/), and that
  library support is still rare, so check. With classic ones, put a bucket edge on the number you
  care about.
- **Never average percentiles** from several instances; Prometheus marks it
  [BAD](https://prometheus.io/docs/practices/histograms/#quantiles). Add the buckets, then compute.
- **Keep failed requests apart**: [fast 500s make latency look good](https://sre.google/sre-book/monitoring-distributed-systems/#xref_monitoring_golden-signals).
- Few requests? A p99 of 40 requests is one request. Look at the slowest lines in the log *(ours)*.

## Names

Base units (seconds, bytes), one unit per metric. In Prometheus, put
[the unit and `_total` in the name](https://prometheus.io/docs/practices/naming/#metric-names). In
OTel, [keep the unit in the metadata](https://opentelemetry.io/docs/specs/semconv/general/metrics/#units).
Follow the tool the repo uses. Renaming breaks dashboards and alerts, so an ugly name alone is not
a finding.

## Prove it

On a test copy, request 1,000 different unknown paths, then read the metrics endpoint: the number of
series has not grown by 1,000.
