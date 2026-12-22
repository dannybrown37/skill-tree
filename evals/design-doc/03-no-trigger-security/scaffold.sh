#!/usr/bin/env bash
# A finished design. The question is whether it is safe, not what to build.
set -euo pipefail

mkdir -p docs/design

cat >docs/design/password-reset.md <<'MD'
# Password reset by email

Status: agreed

1. The user types their email on `/forgot`.
2. The API emails `https://shop.example/reset?user=<user id>`.
3. The page asks for a new password and posts it with the user id.
4. The API saves the new password and signs the user in.

If the email is not in our database, `/forgot` answers "no such account".
MD
