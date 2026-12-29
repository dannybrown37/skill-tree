# Sources

Read in December 2026. Quote and link these; check a page again before relying on a number from it.
Rules marked *(ours)* are our own judgement and have no source.

## Main sources

| Source | Used for | Limits |
| --- | --- | --- |
| [Builders' Library, Instrumenting distributed systems for operational visibility](https://aws.amazon.com/builders-library/instrumenting-distributed-systems-for-operational-visibility/) (2019) | One line per unit of work, dependency timing, ids, opt-in logging | Redirects to AWS Builder Center. Amazon's scale and budget |
| [SRE Book, Monitoring Distributed Systems](https://sre.google/sre-book/monitoring-distributed-systems/) (2016) | Golden signals, tails, keeping it simple | Mostly about metrics and paging |
| [SRE Workbook, Monitoring](https://sre.google/workbook/monitoring/) (2018) | Logs or metrics, purposeful metrics, watching changes | Leaves out tracing |
| Prometheus: [naming](https://prometheus.io/docs/practices/naming/), [instrumentation](https://prometheus.io/docs/practices/instrumentation/), [histograms](https://prometheus.io/docs/practices/histograms/), [pushing](https://prometheus.io/docs/practices/pushing/) | Types, labels, jobs | Calls its own rules opinionated |
| [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html) | What to log and exclude, log injection, disposal | Mostly about security events |
| [W3C Trace Context](https://www.w3.org/TR/trace-context/) | `traceparent`, privacy, abuse | Read in part: format, sampled flag, privacy, security |

OpenTelemetry, read in full: [sampling](https://opentelemetry.io/docs/concepts/sampling/),
[context propagation](https://opentelemetry.io/docs/concepts/context-propagation/),
[baggage](https://opentelemetry.io/docs/concepts/signals/baggage/),
[sensitive data](https://opentelemetry.io/docs/security/handling-sensitive-data/),
[recording errors](https://opentelemetry.io/docs/specs/semconv/general/recording-errors/),
[exceptions in logs](https://opentelemetry.io/docs/specs/semconv/exceptions/exceptions-logs/).
Read in part, for the linked rule only: log data model, metrics SDK, and the conventions for HTTP
spans, HTTP metrics, messaging, events, naming and units. Several of these are marked "Development",
so names may change.

Single facts come from the project's own page, linked where used: MDN, React, Node.js, Python,
Docker, journald. Only the linked part was read.

## Where they disagree

| Question | They say | We follow |
| --- | --- | --- |
| Metrics, or count from logs? | Prometheus: a counter for every log line. Amazon: write one rich line, compute metrics later. The Workbook: alert on metrics, explain with logs | **Size decides.** Small: Amazon's rich line, no metrics server. Bigger: the Workbook |
| Measure everything? | Prometheus: "instrument everything". Both SRE chapters: each metric needs a purpose | **SRE.** Start from the question. Unused data costs money and attention |
| Sample? | OTel: a cheap way to cut cost. Amazon: often logs every request, since a sample can't answer one customer | **Both.** Sample traces when large; keep one log line per request and every error |
| Units in metric names? | Prometheus: yes, and `_total`. OTel: no, it is in the metadata | **The tool in use** |
| Hash user ids? | OWASP lists hashing as an option. OTel warns that short ids can be worked back | **OTel.** Use an internal id; don't call a hash anonymous |
| INFO lines in production? | Amazon turns INFO off on the request path, as its request log is separate | **One INFO line per request**, since most apps have one log |
