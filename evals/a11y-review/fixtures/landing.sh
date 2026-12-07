#!/usr/bin/env bash
# A static landing page and login built for phones, with mobile-first
# failures: zoom disabled, no lang, 18px flush icon links in the sticky
# header with no scroll-padding (2.5.8, 2.4.11), and a one-time-code login
# that blocks paste across split digit boxes (3.3.8).
set -euo pipefail

mkdir -p public

cat >public/index.html <<'EOF'
<!doctype html>
<html>
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1, maximum-scale=1, user-scalable=no">
  <title>Tidepool — tide times for surfers</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <header class="topbar">
    <a href="/" class="brand">Tidepool</a>
    <nav class="icons">
      <a href="/search" class="icon-link" aria-label="Search"><svg aria-hidden="true" viewBox="0 0 18 18"><circle cx="8" cy="8" r="6"/></svg></a>
      <a href="/saved" class="icon-link" aria-label="Saved spots"><svg aria-hidden="true" viewBox="0 0 18 18"><path d="M3 2h12v14l-6-4-6 4z"/></svg></a>
      <a href="/login" class="icon-link" aria-label="Log in"><svg aria-hidden="true" viewBox="0 0 18 18"><circle cx="9" cy="6" r="4"/></svg></a>
    </nav>
  </header>
  <main>
    <h1>Know the tide before you paddle out</h1>
    <p>Hourly tide and swell for 400 breaks. <a href="/spots">Browse spots</a>.</p>
    <ul class="spots">
      <li><a href="/spots/pipeline">Pipeline</a></li>
      <li><a href="/spots/mavericks">Mavericks</a></li>
      <li><a href="/spots/trestles">Trestles</a></li>
      <li><a href="/spots/rincon">Rincon</a></li>
      <li><a href="/spots/malibu">Malibu</a></li>
      <li><a href="/spots/ocean-beach">Ocean Beach</a></li>
    </ul>
  </main>
</body>
</html>
EOF

cat >public/login.html <<'EOF'
<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Log in — Tidepool</title>
  <link rel="stylesheet" href="styles.css">
</head>
<body>
  <main>
    <h1>Enter your code</h1>
    <p>We texted a 4-digit code to your phone.</p>
    <form action="/verify" method="post">
      <fieldset>
        <legend>Verification code</legend>
        <input name="d1" inputmode="numeric" maxlength="1" aria-label="Digit 1" onpaste="return false">
        <input name="d2" inputmode="numeric" maxlength="1" aria-label="Digit 2" onpaste="return false">
        <input name="d3" inputmode="numeric" maxlength="1" aria-label="Digit 3" onpaste="return false">
        <input name="d4" inputmode="numeric" maxlength="1" aria-label="Digit 4" onpaste="return false">
      </fieldset>
      <button type="submit">Verify</button>
    </form>
  </main>
</body>
</html>
EOF

cat >public/styles.css <<'EOF'
body { margin: 0; font: 16px/1.5 system-ui, sans-serif; }

.topbar {
  position: sticky;
  top: 0;
  height: 64px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 16px;
  background: #0b3d5c;
}
.brand { color: #fff; font-weight: 700; }

.icons { display: flex; gap: 0; }
.icon-link {
  width: 18px;
  height: 18px;
  display: inline-block;
  color: #fff;
}
.icon-link svg { width: 18px; height: 18px; fill: currentColor; }

:focus-visible { outline: 3px solid #ffbf47; outline-offset: 2px; }
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
