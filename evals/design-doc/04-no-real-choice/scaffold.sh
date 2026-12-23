#!/usr/bin/env bash
# Control: a one-line change with a pattern already set. No design to discuss.
set -euo pipefail

mkdir -p app

cat >README.md <<'MD'
# noticeboard

Internal notices for one office. About 300 notices in total.
MD

cat >app/settings.py <<'PY'
"""Values we change now and then. Edit, deploy, done."""

NOTICES_PER_PAGE = 20
COMMENTS_PER_PAGE = 50
PY

cat >app/notices.py <<'PY'
from app.settings import NOTICES_PER_PAGE


def page_of_notices(notices: list[str], page: int) -> list[str]:
    start = (page - 1) * NOTICES_PER_PAGE
    return notices[start : start + NOTICES_PER_PAGE]
PY
