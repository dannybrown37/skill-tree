#!/usr/bin/env bash
# One small function with no tests yet.
set -euo pipefail

cat >slug.py <<'EOT'
import re


def slugify(title: str) -> str:
    """Lower-case the title and join its words with single hyphens."""
    return re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")
EOT
