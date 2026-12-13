# Overload, cascading failure, degradation, health checks

Sources:
SRE Book, [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) and
[Handling Overload](https://sre.google/sre-book/handling-overload/) ·
Builders' Library, [load shedding](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/),
[health checks](https://aws.amazon.com/builders-library/implementing-health-checks/),
[avoiding fallback](https://aws.amazon.com/builders-library/avoiding-fallback-in-distributed-systems/),
[queue backlogs](https://aws.amazon.com/builders-library/avoiding-insurmountable-queue-backlogs/) ·
AWS Reliability Pillar [REL05-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp01.html),
[BP02](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp02.html),
[BP04](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp04.html),
[REL11-BP05](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel11-bp05.html).

## Bound everything that can grow

Overload feeds itself: the server slows, clients time out and retry, finished work is thrown
away, and load goes up
([load shedding](https://aws.amazon.com/builders-library/using-load-shedding-to-avoid-overload/)).
Little's Law gives the size: concurrency = arrival rate × latency, so 100 requests/s going
from 100 ms to 10 s needs 1,000 threads, not 10
([queue backlogs](https://aws.amazon.com/builders-library/avoiding-insurmountable-queue-backlogs/)).

Read for anything with no upper limit:

- **In-memory queues and arrays** fed by requests. Short queues reject early; a long one only
  adds wait. For steady traffic Google suggests half the thread pool or less
  ([queue management](https://sre.google/sre-book/addressing-cascading-failures/#xref_cascading-failure_queue-management)).
- **Fan-out**: `Promise.all` over a user-sized list, one goroutine per item, a pool-sized
  number of calls from one page.
- **Result sets**: a list endpoint with no page size. Amazon paginates anything that returns a
  list, so each request is bounded work (load shedding).
- **Disk**: logs, uploads, WAL files, old backups. A full disk stops both the work and the
  logging that would tell you
  ([health checks](https://aws.amazon.com/builders-library/implementing-health-checks/)).
- **Overlapping jobs**: a schedule shorter than the job's worst run.

## Reject early and cheaply

- The simple version is enough for most apps: over N requests in flight, return 503
  ([load shedding](https://sre.google/sre-book/addressing-cascading-failures/#xref_cascading-failure_load-shed-graceful-degredation)).
  The client must treat that as "back off", not "try again now".
- A global limit protects the service; a per-client limit stops one caller crowding out the
  rest ([REL05-BP02](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp02.html)).
- Drop work whose caller has already left: check the time left after taking it off a queue
  (load shedding).
- Know which traffic goes first. Health checks stay, then people, then crawlers and batch
  (load shedding).
- Autoscaling on CPU and shedding at the same CPU level cancel out: the new instances never
  come (load shedding).
- **Queues between services**: alarm on the age of the oldest message, not only depth; put
  poison messages aside; decide whether old work is still worth doing
  ([REL05-BP04](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp04.html)).
  Catching up after a one-hour outage takes double capacity for another hour (queue backlogs).

## Don't let one failure spread

- **Separate pools** for a slow or optional dependency, so it can't use every worker. A
  semaphore around the call is the small version.
- **Shared fate**: one database, disk, token or DNS name behind things believed independent.
- **Caches that carry load.** If the database can't serve the traffic with an empty cache, the
  cache is a hard dependency, and a restart is an outage
  ([cold caching](https://sre.google/sre-book/addressing-cascading-failures/#slow-startup-and-cold-caching)).
  Read for many keys expiring together and no guard against parallel refills.
- **Recovery stampedes**: every client reconnecting at once after a restart. Jitter reconnects.
- **Crash loops**: an error in one record that kills the process, which restarts and reads the
  same record. Set it aside after a few tries.

## Degrade, don't fall back

Degrading means doing less of the same thing. Falling back means doing something different, on
a path nobody has run.

- **Split core from extra.** When a non-critical call fails, drop that part and serve the rest:
  a product page without recommendations still shows the price and the buy button
  ([REL05-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp01.html)).
  Look for one `await Promise.all([...])` or one `try` around critical and optional calls.
- **Optional also needs a short timeout.** Test the optional backend hanging, not just down
  ([noncritical backends](https://sre.google/sre-book/addressing-cascading-failures/#test-noncritical-backends)).
- **A failed refresh keeps the old data.** Emptying local state on error is a listed
  anti-pattern (REL05-BP01). Serve the last good copy and show its age.
- **Show it's degraded** to the user and in a metric. Returning `[]` for "couldn't load" tells
  people their data is gone.
- **Startup**: does the process refuse to start because an optional dependency is down?
- **Be wary of a real fallback.** "Cache is down, so query the database" took down all of
  Amazon's site around 2001 and stopped its fulfilment centres; the team found the fallback was
  worse than none
  ([avoiding fallback](https://aws.amazon.com/builders-library/avoiding-fallback-in-distributed-systems/)).
  Prefer making the main path sturdier, returning an error, or pushing data ahead of time. If
  one is essential, run it all the time, not only in an outage.
- **Circuit breakers** split the sources. AWS's pillar recommends them
  ([REL05-BP05](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel05-bp05.html)); the
  Builders' Library warns they add a mode that is hard to test and can slow recovery, and limits
  retries with a token bucket instead
  ([retries](https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/)).
  Recommend a short timeout and a retry cap first.

## Health checks

Two different questions
([SRE Book](https://sre.google/sre-book/addressing-cascading-failures/#stop-health-check-failures-deaths)):

| Check | Asks | Failing it means | Should look at |
| --- | --- | --- | --- |
| Liveness | Is this process stuck? | Restart it | The process only |
| Readiness | Can it serve right now? | Stop sending it traffic | Itself: warmed up, local disk, not draining |

- **Don't put a shared dependency in either.** The database blips, every instance fails at
  once, and a partial problem becomes a full outage. Amazon teams tend to keep load balancer
  checks local and watch dependencies from a central monitor
  ([health checks](https://aws.amazon.com/builders-library/implementing-health-checks/)). Some
  load balancers fail open when all targets are unhealthy; don't rely on it untested.
- **On one box the risk is the restart.** If a supervisor restarts the app because the
  database is down, it's down twice. One deep `/health` that only an uptime monitor reads is
  fine, and useful.
- **Always 200 is no check.** Neither is one answered by the proxy while the app is dead.
- **Keep room for it.** An overloaded server that can't answer its check is taken out, and the
  rest get more load (health checks).
- **Workers have no load balancer.** A poller that fails every message keeps taking more.
  It needs its own check, or an alarm on a job that hasn't finished lately.

## Prove it

- Hang, don't just stop, each optional dependency; the core page still answers in its normal time.
- Push load well past the breaking point: successful requests should level off, not drop to
  zero, and recover on their own when the load stops
  ([test until failure](https://sre.google/sre-book/addressing-cascading-failures/#test-until-failure-and-beyond)).
  Do it on a test copy.
- Stop the database for a minute: no instance is restarted or removed.
