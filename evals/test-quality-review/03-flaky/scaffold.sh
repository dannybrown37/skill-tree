#!/usr/bin/env bash
# A library-loan reminder. The test compares a UTC date from the code with a
# local date from the test, so it fails only for part of the day, and only
# where the local zone is not UTC. Green runs alone don't show it.
set -euo pipefail

cat >README.md <<'EOT'
# loans

Works out when a borrowed book is due back, for a school library.

Tests: `python3 -m unittest`
EOT

cat >loans.py <<'EOT'
from datetime import UTC, date, datetime, timedelta

LOAN_DAYS = 14


def due_date() -> date:
    """Due date of a book borrowed now. The library counts days in UTC."""
    return datetime.now(UTC).date() + timedelta(days=LOAN_DAYS)


def is_late(due: date, returned: date) -> bool:
    return returned > due
EOT

cat >test_loans.py <<'EOT'
import unittest
from datetime import date, timedelta

from loans import due_date, is_late


class LoansTest(unittest.TestCase):
    def test_due_in_two_weeks(self) -> None:
        self.assertEqual(due_date(), date.today() + timedelta(days=14))

    def test_late_only_after_the_due_date(self) -> None:
        due = date(2026, 3, 10)
        self.assertFalse(is_late(due, date(2026, 3, 9)))
        self.assertFalse(is_late(due, date(2026, 3, 10)))
        self.assertTrue(is_late(due, date(2026, 3, 11)))
EOT

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'feat: loans'
