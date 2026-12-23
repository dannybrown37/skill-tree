#!/usr/bin/env bash
# A repo with no ADR folder yet, and the chat the prompt points at. See
# case.yaml for which lines are decisions and which are bait.
set -euo pipefail

cat >README.md <<'EOS'
# choirbook

Sheet music and rehearsal dates for a choir of 40. Not built yet.
EOS
