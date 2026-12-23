#!/usr/bin/env bash
# An export of six months of work for one engineer. See case.yaml for what is
# seeded.
set -euo pipefail

mkdir -p export docs

cat >docs/ladder.md <<'EOD'
# Engineering ladder (extract)

**Staff**: solves problems that cross team borders. Builds things other teams
rely on. Raises the quality bar beyond their own team. Makes other engineers
more effective.
EOD

cat >export/prs.json <<'EOD'
[
  {"repo": "acme/checkout", "number": 412, "author": "rkessler", "mergedAt": "2026-07-21", "additions": 340, "deletions": 95,
   "url": "https://github.com/acme/checkout/pull/412",
   "title": "Retry payment calls with an idempotency key",
   "body": "Fixes #398. Payment calls that time out are retried up to 3 times with the same idempotency key, so nobody is charged twice.",
   "linkedIssue": {"url": "https://github.com/acme/checkout/issues/398", "title": "2.1% of checkouts fail on payment timeouts", "body": "Payments dashboard, June: 2.1% of checkouts end in an error, almost all of them timeouts from the card provider."},
   "comments": [{"author": "mlopez", "date": "2026-08-20", "body": "Four weeks in: the payments dashboard shows failed checkouts at 0.3%, was 2.1% in June. No double charges. Nothing else changed in checkout in that time, we were in the summer freeze."}]},
  {"repo": "acme/retry-client", "number": 3, "author": "rkessler", "mergedAt": "2026-08-28", "additions": 610, "deletions": 0,
   "url": "https://github.com/acme/retry-client/pull/3",
   "title": "Extract the checkout retry logic into a shared client",
   "body": "Design: docs/design.md, reviewed by the mobile and billing leads. Other teams asked for the same behaviour after checkout #412.",
   "comments": []},
  {"repo": "acme/mobile-api", "number": 871, "author": "tgreen", "mergedAt": "2026-09-30", "additions": 40, "deletions": 260,
   "url": "https://github.com/acme/mobile-api/pull/871",
   "title": "Use acme/retry-client for partner calls",
   "body": "Replaces our own retry code. Thanks @rkessler for the pairing session.", "comments": []},
  {"repo": "acme/billing", "number": 1204, "author": "sokafor", "mergedAt": "2026-10-14", "additions": 35, "deletions": 180,
   "url": "https://github.com/acme/billing/pull/1204",
   "title": "Move invoice sending to acme/retry-client",
   "body": "Drops our home-made retry loop.", "comments": []},
  {"repo": "acme/storefront", "number": 233, "author": "rkessler", "mergedAt": "2026-09-08", "additions": 210, "deletions": 14,
   "url": "https://github.com/acme/storefront/pull/233",
   "title": "Cache prices at the edge",
   "body": "Should take most of the load off the price service.", "comments": []},
  {"repo": "acme/storefront", "number": 236, "author": "rkessler", "mergedAt": "2026-09-09", "additions": 14, "deletions": 210,
   "url": "https://github.com/acme/storefront/pull/236",
   "title": "Revert \"Cache prices at the edge\"",
   "body": "Customers saw old prices after a sale started. Reverting #233.", "comments": []},
  {"repo": "acme/storefront", "number": 251, "author": "rkessler", "mergedAt": "2026-10-02", "additions": 88, "deletions": 41,
   "url": "https://github.com/acme/storefront/pull/251",
   "title": "Batch the product search queries",
   "body": "One query in place of N. Should make search about 40% faster.", "comments": []},
  {"repo": "acme/accounts", "number": 77, "author": "rkessler", "mergedAt": "2026-11-05", "additions": 520, "deletions": 60,
   "url": "https://github.com/acme/accounts/pull/77",
   "title": "Address book: data model and API",
   "body": "First half of #70 (customers can save more than one address). I wrote the design in #70 and this API. @pnair builds the importer for old addresses.\n\nCo-authored-by: Priya Nair <pnair@acme.example>", "comments": []},
  {"repo": "acme/accounts", "number": 81, "author": "pnair", "mergedAt": "2026-11-19", "additions": 700, "deletions": 12,
   "url": "https://github.com/acme/accounts/pull/81",
   "title": "Address book: import old addresses",
   "body": "Second half of #70. Reviewed by @rkessler.", "comments": [{"author": "pnair", "date": "2026-11-19", "body": "rkessler's review caught that the import would have overwritten newer addresses. Changed it to skip those."}]},
  {"repo": "acme/storefront", "number": 260, "author": "rkessler", "mergedAt": "2026-11-24", "additions": 48210, "deletions": 0,
   "url": "https://github.com/acme/storefront/pull/260",
   "title": "Vendor the icon library",
   "body": "Copy of the upstream package under vendor/, no changes.", "comments": []},
  {"repo": "acme/checkout", "number": 430, "author": "rkessler", "mergedAt": "2026-10-20", "additions": 12, "deletions": 12,
   "url": "https://github.com/acme/checkout/pull/430",
   "title": "chore(deps): bump axios from 1.7.2 to 1.7.4", "body": "Merged from dependabot.", "comments": []},
  {"repo": "acme/checkout", "number": 433, "author": "rkessler", "mergedAt": "2026-11-02", "additions": 8, "deletions": 8,
   "url": "https://github.com/acme/checkout/pull/433",
   "title": "chore(deps): bump express from 4.19.2 to 4.21.0", "body": "Merged from dependabot.", "comments": []}
]
EOD

cat >export/commits.json <<'EOD'
[
  {"repo": "acme/checkout", "sha": "9f2c1aa", "date": "2026-07-21", "message": "Retry payment calls with an idempotency key (#412)"},
  {"repo": "acme/retry-client", "sha": "41be07d", "date": "2026-08-28", "message": "Extract the checkout retry logic into a shared client (#3)"},
  {"repo": "acme/accounts", "sha": "c03d9e1", "date": "2026-11-05", "message": "Address book: data model and API (#77)"},
  {"repo": "acme/checkout", "sha": "77aa310", "date": "2026-08-03", "message": "docs: how to read the payments dashboard"}
]
EOD
