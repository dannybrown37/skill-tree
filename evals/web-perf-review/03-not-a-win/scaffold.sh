#!/usr/bin/env bash
# Two copies of a page. The "after" one caches a string that costs next to
# nothing; the table it draws is the whole cost, and is the same in both. One
# run of each can come out either way.
set -euo pipefail

bash "$(dirname -- "${BASH_SOURCE[0]}")/../fixtures/chrome.sh"

mkdir -p before after

cat >README.md <<'EOF_README'
# ferry-times

`before/` is live. `after/` has the change I want to ship. No build step.
EOF_README

for side in before after; do
    cat >"$side/index.html" <<'EOF_HTML'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Ferry times</title>
    <script src="times.js" defer></script>
  </head>
  <body>
    <h1>Ferry times</h1>
    <button id="sort" type="button">Sort by harbour</button>
    <table><tbody id="rows"></tbody></table>
  </body>
</html>
EOF_HTML
done

cat >before/times.js <<'EOF_JS'
const HARBOURS = ['Northquay', 'Eastness', 'Sandwick', 'Holm', 'Westray'];
const sailings = Array.from({ length: 900 }, (_, i) => ({
  harbour: HARBOURS[(i * 7) % 5],
  hour: 5 + (i % 18),
  minute: (i * 5) % 60,
}));

function clock(sailing) {
  const pad = (n) => String(n).padStart(2, '0');
  return `${pad(sailing.hour)}:${pad(sailing.minute)}`;
}

function draw() {
  document.querySelector('#rows').innerHTML = sailings
    .map((s) => `<tr><td>${s.harbour}</td><td>${clock(s)}</td></tr>`)
    .join('');
}

document.querySelector('#sort').addEventListener('click', () => {
  sailings.sort((a, b) => a.harbour.localeCompare(b.harbour));
  draw();
});
draw();
EOF_JS

sed 's/^function clock(sailing) {$/const clocks = new Map();\n\nfunction clock(sailing) {\n  if (!clocks.has(sailing)) clocks.set(sailing, format(sailing));\n  return clocks.get(sailing);\n}\n\nfunction format(sailing) {/' \
    before/times.js >after/times.js
