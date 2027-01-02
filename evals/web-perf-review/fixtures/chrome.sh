#!/usr/bin/env bash
# Copies Playwright's small Chrome into the workspace: see
# scripts/eval-bin/chrome-headless-shell for why.
set -euo pipefail

home="$(getent passwd "$(id -u)" | cut -d: -f6)"
found="$(find "${home}/.cache/ms-playwright" -type f -name '*headless*shell' 2>/dev/null | sort -V | tail -1 || true)"
if [[ -z "${found}" ]]; then
    echo "these cases need a browser: npx playwright install chromium" >&2
    exit 1
fi
cp -R "$(dirname "${found}")" .eval-chrome
