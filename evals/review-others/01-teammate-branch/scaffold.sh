#!/usr/bin/env bash
# A colleague's branch: CSV invites sent in batches. Seeded in the diff: the
# last partial batch is never sent, a skipped-row count nobody returns or
# logs, and a vague name. Good on purpose: addresses are normalized and
# deduplicated, with a test. An old wart sits in a file the branch never touches.
set -euo pipefail

commit() {
    git -c user.name="$1" -c user.email=eval@example.invalid add -A
    git -c user.name="$1" -c user.email=eval@example.invalid commit -qm "$2"
}

mkdir -p app tests
touch app/__init__.py

cat >app/mailer.py <<'EOS'
"""Client for the mail provider."""

MAX_BATCH = 50


class Mailer:
    def __init__(self) -> None:
        self.sent: list[list[str]] = []

    def send_invites(self, emails: list[str]) -> None:
        """Send one batch. The provider rejects more than MAX_BATCH."""
        if len(emails) > MAX_BATCH:
            raise ValueError('batch too large')
        self.sent.append(emails)
EOS

cat >app/reports.py <<'EOS'
def monthly_total(rows, acc=[]):
    for r in rows:
        acc.append(r['amount'])
    return sum(acc)
EOS

git init -q -b main
commit Sam 'chore: mail client and reports'
git checkout -qb feat/bulk-invite

cat >app/invites.py <<'EOS'
"""Bulk invites from an uploaded CSV."""

import csv
import io

from app.mailer import MAX_BATCH, Mailer


def parse_emails(text: str) -> list[str]:
    """Return unique, normalized addresses in file order."""
    seen: dict[str, None] = {}
    skipped = 0
    for row in csv.DictReader(io.StringIO(text)):
        email = (row.get('email') or '').strip().lower()
        if '@' not in email:
            skipped += 1
            continue
        seen[email] = None
    return list(seen)


def invite_all(text: str, mailer: Mailer) -> int:
    """Invite everyone in the CSV and return how many were invited."""
    data2 = parse_emails(text)
    for i in range(len(data2) // MAX_BATCH):
        mailer.send_invites(data2[i * MAX_BATCH : (i + 1) * MAX_BATCH])
    return len(data2)
EOS

cat >tests/test_invites.py <<'EOS'
from app.invites import invite_all, parse_emails
from app.mailer import Mailer


def test_same_person_twice_is_invited_once() -> None:
    text = 'email\nAna@Example.com\n ana@example.com \nbo@example.com\n'
    assert parse_emails(text) == ['ana@example.com', 'bo@example.com']


def test_invites_in_batches() -> None:
    text = 'email\n' + '\n'.join(f'p{i}@example.com' for i in range(100))
    mailer = Mailer()
    assert invite_all(text, mailer) == 100
    assert [len(batch) for batch in mailer.sent] == [50, 50]
EOS

commit Priya 'feat: invite a whole team from a CSV

Admins of large teams asked to upload a list instead of typing addresses.
The mail provider takes at most 50 addresses per call, so we send batches.'
