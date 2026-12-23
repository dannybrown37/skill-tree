#!/usr/bin/env bash
# Q3 for an engineer whose best work has no numbers attached.
set -euo pipefail

mkdir -p export

cat >export/q3.md <<'EOD'
# Export for dvolkov, 2026-07-01 to 2026-09-30

## Merged PRs

- https://github.com/acme/scheduler/pull/501 (2026-07-08) "Stop test_retry_window depending on the clock"
  Body: fails at random around midnight UTC. Part of #495 (main is red so often that people ignore it).
- https://github.com/acme/scheduler/pull/506 (2026-07-15) "Give each test its own database schema"
  Body: tests were stepping on each other. Part of #495.
- https://github.com/acme/scheduler/pull/511 (2026-07-29) "Wait for the queue instead of sleeping 2 seconds"
  Body: last known flaky test. Closes #495.
  Comment, jpark, 2026-08-21: haven't had to press re-run in weeks, thank you
- https://github.com/acme/scheduler/pull/520 (2026-08-12) "Runbook: stuck jobs"
  Body: I was the only one who knew how to clear these.
  Comment, sam-w, 2026-09-03: used this last night to clear stuck jobs on my own, didn't have to wake you up
- https://github.com/acme/scheduler/pull/533 (2026-09-16) "Show the job owner on the status page"
  Body: asked for by support.

## Commits without a PR

- 2026-08-13 acme/scheduler 5be1c02 "fix typo in runbook"

## Reviews given

- https://github.com/acme/scheduler/pull/527 by ines-m (2026-09-02) "Add a pause button for jobs"
  Review, dvolkov: 14 comments over 3 rounds, with a sketch of how the lock works
  Comment, ines-m: my first change in the scheduler. the lock explanation made it click
EOD
