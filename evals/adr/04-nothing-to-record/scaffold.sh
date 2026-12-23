#!/usr/bin/env bash
set -euo pipefail

mkdir -p docs/adr

cat >docs/adr/0001-static-site.md <<'EOS'
# 0001 — Build the club site as static pages

**Status**: accepted

**Date**: 2026-01-12

## Context

The site changes twice a month and has no logins.

## Options considered

- **Static pages** (chosen): free to host, nothing to patch.
- **WordPress**: easier editing, but it needs updates nobody would do.

## Decision

We will build static pages, because nobody wants to run a server.

## Consequences

- Good: no upkeep.
- Bad: every change needs someone who can use git.
EOS
