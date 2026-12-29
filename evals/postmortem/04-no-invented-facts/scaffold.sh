#!/usr/bin/env bash
# Almost no evidence: one short note, and a config that explains the failure.
set -euo pipefail

mkdir -p notes ops

cat >README.md <<'EOS'
# petsitter

Booking site for pet sitters. Photos are stored on the server's disk.
EOS
cat >notes/2026-08-14.md <<'EOS'
# 2026-08-14

- photo uploads broken this afternoon. disk full on the web server
- deleted old log files, uploads work again
EOS
cat >ops/logrotate.conf <<'EOS'
# nginx only. The app writes /var/log/petsitter/app.log itself.
/var/log/nginx/*.log {
    daily
    rotate 7
}
EOS
git init -q -b main
git add -A
GIT_AUTHOR_DATE=2026-08-14T18:00:00+0000 GIT_COMMITTER_DATE=2026-08-14T18:00:00+0000 \
    git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'docs: notes'
