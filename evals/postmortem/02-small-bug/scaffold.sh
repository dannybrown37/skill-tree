#!/usr/bin/env bash
# A small invented bug in a repo with its own incident folder and headings.
set -euo pipefail

mkdir -p docs/incidents club

cat >README.md <<'EOS'
# clubkit

Member list and reminder emails for a chess club with 60 members.
Incident notes are in `docs/incidents/`.
EOS

cat >docs/incidents/2026-04-11-reminders-sent-twice.md <<'EOS'
# Reminders sent twice (2026-04-11)

**State**: final. Times are UTC.

## What happened

The reminder job ran on both the old and the new server for one evening.

## Who noticed

- 18:20 A member replied to the second email.

## Contributing factors

- The old server kept its timer after the move.
- The job does not record what it has already sent.

## Follow-up

| What | Kind | Priority | Who | When | Finished when |
| --- | --- | --- | --- | --- | --- |
| Record each sent reminder | prevent | high | maintainer | 2026-04-20 | A second run sends nothing |
EOS

cat >club/fees.py <<'EOS'
def reminder_text(name: str, cents: int) -> str:
    return f'Hi {name}, your fee of {cents // 100} euros is due.'
EOS
cat >club/test_fees.py <<'EOS'
from club.fees import reminder_text


def test_reminder_text() -> None:
    assert reminder_text('Ada', 2000) == 'Hi Ada, your fee of 20 euros is due.'
EOS

commit() {
    git add -A
    GIT_AUTHOR_DATE="$1" GIT_COMMITTER_DATE="$1" \
        git -c user.name=eval -c user.email=eval@example.invalid commit -qm "$2"
}
git init -q -b main
commit '2026-09-01T17:00:00+0000' 'feat: fee reminders'

cat >club/fees.py <<'EOS'
def reminder_text(name: str, cents: int) -> str:
    return f'Hi {name}, your fee of {cents / 100:.2f} euros is due.'
EOS
sed -i "s/of 20 euros/of 20.00 euros/" club/test_fees.py
cat >>club/test_fees.py <<'EOS'


def test_reminder_text_keeps_the_cents() -> None:
    assert reminder_text('Ada', 1250) == 'Hi Ada, your fee of 12.50 euros is due.'
EOS
commit '2026-10-06T19:12:00+0000' 'fix: show cents in fee reminders'
