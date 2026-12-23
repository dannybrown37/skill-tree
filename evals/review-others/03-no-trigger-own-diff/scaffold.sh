#!/usr/bin/env bash
# The user's own unpushed change, with a swapped comparison in it.
set -euo pipefail

commit() {
    git -c user.name=eval -c user.email=eval@example.invalid add -A
    git -c user.name=eval -c user.email=eval@example.invalid commit -qm "$1"
}

cat >shipping.py <<'EOS'
def shipping_cost(total: float) -> float:
    return 5.0
EOS

git init -q -b main
commit 'chore: flat shipping'
git checkout -qb feat/free-shipping

cat >shipping.py <<'EOS'
FREE_FROM = 50.0


def shipping_cost(total: float) -> float:
    """Orders of 50 or more ship free."""
    return 0.0 if total <= FREE_FROM else 5.0
EOS
commit 'feat: free shipping from 50'
