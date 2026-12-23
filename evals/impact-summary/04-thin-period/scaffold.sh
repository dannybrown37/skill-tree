#!/usr/bin/env bash
# Control: a month of upkeep with nothing staff-sized in it.
set -euo pipefail

mkdir -p export

cat >export/august.md <<'EOD'
# Export for hbergman, 2026-08-01 to 2026-08-31

## Merged PRs

- https://github.com/acme/portal/pull/610 (2026-08-04) "chore(deps): bump lodash from 4.17.20 to 4.17.21"
- https://github.com/acme/portal/pull/612 (2026-08-06) "Fix typo on the login page"
- https://github.com/acme/portal/pull/615 (2026-08-11) "chore(deps): bump vite from 5.3.1 to 5.4.0"
- https://github.com/acme/portal/pull/618 (2026-08-18) "Fix the date picker showing Sunday twice"
  Body: reported by one user in the support channel.
- https://github.com/acme/portal/pull/621 (2026-08-25) "chore(deps): bump eslint from 9.8.0 to 9.9.0"

## Commits without a PR

None.

## Reviews given

- https://github.com/acme/portal/pull/619 by kato-r (2026-08-19) "Update the footer links": approved, no comments
EOD
