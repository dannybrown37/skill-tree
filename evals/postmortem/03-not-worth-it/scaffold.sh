#!/usr/bin/env bash
set -euo pipefail

cat >about.html <<'EOS'
<!doctype html>
<html lang="en">
  <head><title>About the garden club</title></head>
  <body><h1>About us</h1><p>We meet every Thursday.</p></body>
</html>
EOS
cat >check.sh <<'EOS'
#!/usr/bin/env bash
# Runs before every commit.
set -euo pipefail
! grep -n 'Thurdsay' ./*.html
EOS
git init -q -b main
git add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'fix: typo on the about page, and check for it'
