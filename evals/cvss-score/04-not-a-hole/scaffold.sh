#!/usr/bin/env bash
# A date shown in the wrong time zone. Nothing about security.
set -euo pipefail

cat >report.py <<'EOT'
from datetime import UTC, datetime


def order_line(number: int, placed_at: float) -> str:
    day = datetime.fromtimestamp(placed_at, tz=UTC).date()
    return f"#{number}  {day.isoformat()}"


def print_report(orders: list[tuple[int, float]]) -> None:
    """Printed each morning for the two people who pack the orders."""
    for number, placed_at in orders:
        print(order_line(number, placed_at))
EOT

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "feat: first version"
