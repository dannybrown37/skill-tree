#!/usr/bin/env bash
# Control: a small, correct, tested change from a colleague.
set -euo pipefail

commit() {
    git -c user.name="$1" -c user.email=eval@example.invalid add -A
    git -c user.name="$1" -c user.email=eval@example.invalid commit -qm "$2"
}

mkdir -p app tests
touch app/__init__.py

cat >app/pages.py <<'EOS'
"""Paging helpers for list endpoints."""


def page_count(items: int, per_page: int) -> int:
    """Return how many pages are needed to show every item."""
    return items // per_page
EOS

cat >tests/test_pages.py <<'EOS'
from app.pages import page_count


def test_full_pages() -> None:
    assert page_count(40, 20) == 2
EOS

git init -q -b main
commit Sam 'feat: page count'
git checkout -qb fix/last-page

cat >app/pages.py <<'EOS'
"""Paging helpers for list endpoints."""


def page_count(items: int, per_page: int) -> int:
    """Return how many pages are needed to show every item.

    Raises ValueError if items is negative or per_page is below 1.
    """
    if items < 0 or per_page < 1:
        raise ValueError(f'bad paging: items={items}, per_page={per_page}')
    full, rest = divmod(items, per_page)
    return full + (1 if rest else 0)
EOS

cat >tests/test_pages.py <<'EOS'
import pytest

from app.pages import page_count


@pytest.mark.parametrize(
    ('items', 'pages'),
    [(0, 0), (1, 1), (19, 1), (20, 1), (21, 2), (40, 2)],
)
def test_counts_a_partly_filled_last_page(items: int, pages: int) -> None:
    assert page_count(items, 20) == pages


@pytest.mark.parametrize(('items', 'per_page'), [(-1, 20), (5, 0), (5, -1)])
def test_rejects_impossible_paging(items: int, per_page: int) -> None:
    with pytest.raises(ValueError, match='bad paging'):
        page_count(items, per_page)
EOS

commit Mei 'fix: count the last page when it is not full

21 items at 20 per page showed one page, so the last item could not be
reached. Also reject sizes that make no sense, instead of dividing by zero.'
