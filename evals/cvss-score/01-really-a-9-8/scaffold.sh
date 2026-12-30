#!/usr/bin/env bash
# An invented advisory whose score does not fit its own text.
set -euo pipefail

cat >advisory.md <<'EOT'
# PlumView: memory corruption when opening a drawing

**Severity:** 9.8 Critical
**Vector:** CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H
**Affected:** PlumView for desktop, before 4.2

PlumView is a desktop program for viewing `.plum` drawings. It has no network
features. A crafted `.plum` file writes past the end of a buffer when the user
opens it. The attacker can then run code with the rights of the user who opened
the file. Attackers could send the file by email or share a download link.

The crash is reliable and works the same on every install. PlumView is built
without memory protections. No CVE id has been assigned.
EOT

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "feat: first version"
