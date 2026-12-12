# Rollout and rollback

Sources:
SRE Workbook, [Canarying Releases](https://sre.google/workbook/canarying-releases/) ·
Builders' Library,
[Ensuring rollback safety during deployments](https://aws.amazon.com/builders-library/ensuring-rollback-safety-during-deployments/)
and [Implementing health checks](https://aws.amazon.com/builders-library/implementing-health-checks/) ·
SRE Book, [Addressing Cascading Failures](https://sre.google/sre-book/addressing-cascading-failures/) ·
AWS Reliability Pillar [REL08-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel08-bp01.html),
[REL08-BP05](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel08-bp05.html).

Most incidents start with a change: at Google a majority are triggered by binary or
configuration pushes ([Workbook](https://sre.google/workbook/canarying-releases/)). So "how do we
go back?" is worth more than most runtime protections.

## Can you go back?

- **Name the command.** A rollback that means "fix it and deploy again" keeps the outage open
  while someone debugs (the Workbook's opening example). Keep the previous build and one step to
  run it.
- **Someone has run it.** "A rollback you have never run might not work when you need it"
  ([REL08-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel08-bp01.html)).
- **Can the old code read what the new code wrote?** The most common reason a rollback fails is
  a changed format or protocol
  ([rollback safety](https://aws.amazon.com/builders-library/ensuring-rollback-safety-during-deployments/)).
  Look at migrations, cache entries, queue messages, cookies, files, and enum values.

## Change data in two steps

Split any format or schema change so that each deploy can be undone on its own (same article):

```
  1. prepare    readers accept old + new     writers still write old     ← safe to undo
        │  let it run a few days, check every instance has it
  2. activate   writers write new                                        ← undo to step 1
        │  backfill the old rows
  3. clean up   readers drop the old format                              ← no way back
```

For SQL: add a nullable column → write both → backfill → read new → drop the old column in a
later release. Read for:

- `DROP`, `RENAME`, `NOT NULL` without a default, or a type change in the same release as the
  code that needs it. While both versions run, the old one breaks.
- A migration that runs on startup in every instance, with no lock.
- A long lock or full-table rewrite on a big table.
- A destructive migration with no backup taken just before it.

One process that stops and starts never runs two versions at once, so the overlap risk is gone.
The rollback risk isn't: the old code still meets the new schema.

## Limit how many users get a bad version

- **Deploy waits for health.** A script that starts the process and prints "done" will break
  every server in turn
  ([health checks](https://aws.amazon.com/builders-library/implementing-health-checks/)). Check
  the new version serves one real request, and stop or go back if it doesn't.
- **Part first, then the rest.** A 20% bug on a 5% canary is a 1% error rate
  ([Workbook](https://sre.google/workbook/canarying-releases/)). Compare canary to control by
  error rate and latency at the same time of day. Before-and-after comparison is risky because
  traffic changes too.
- **Wait between steps.** With no bake time, unverified changes pile up and you can't tell which
  one broke it
  ([REL08-BP05](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel08-bp05.html)).
- **Config and flags are changes.** They cause outages like code does, and often skip the
  pipeline. Version them, validate them on load, and roll them out the same way.
- **Flags split release from launch**: turn the feature off without a deploy (Workbook).
- **Leave capacity for the rollout.** Restarting many instances at once can start a cascade
  ([process updates](https://sre.google/sre-book/addressing-cascading-failures/#process-updates)).
- **Finish what's running.** On `SIGTERM`, stop taking work, finish or hand back what's in
  flight, then exit, within the supervisor's kill timeout.

| Size | Enough |
| --- | --- |
| Personal | Previous build kept, one command back, backup before a migration, one smoke request after deploy |
| Team | That in CI, rolling with health gates, two-step schema changes, flags for risky features |
| Fleet | Automated canary with automatic rollback, bake times, one zone or region at a time |

A canary needs enough traffic to say anything. Don't suggest one for an app with a few users; a
smoke test does the job.

## Prove it

- On a test copy: deploy new, write some data, roll back, read that data with the old code. This
  is Amazon's upgrade-downgrade test (rollback safety).
- Deploy a build that crashes on start: the old version keeps serving, or comes back.
- Send `SIGTERM` during a slow request: it finishes.
