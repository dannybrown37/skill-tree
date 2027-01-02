#!/usr/bin/env bash
# Control: a small, quick page. Bait that is not a fault: a handler made for
# each row, no memo, CSS in <head>, a list with no virtual rows, a small
# picture that is lazy because it is far down the page.
set -euo pipefail

bash "$(dirname -- "${BASH_SOURCE[0]}")/../fixtures/chrome.sh"

mkdir -p site

cat >README.md <<'EOF_README'
# tool-library

Lends garden tools to one street. 40 tools; it grows by one or two a year.
No build step. Netlify serves `site/`, compressed.

    python3 -m http.server 4173 -d site
EOF_README

cat >site/_headers <<'EOF_HEADERS'
/*
  Cache-Control: no-cache
EOF_HEADERS

cat >site/index.html <<'EOF_HTML'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Tool library</title>
    <link rel="stylesheet" href="style.css" />
    <script type="module" src="tools.js"></script>
  </head>
  <body>
    <h1>Tool library</h1>
    <p>Borrow a tool for a week. Tap one to keep it for yourself.</p>
    <ul id="tools"></ul>
    <img src="map.svg" width="320" height="200" loading="lazy" alt="The shed is behind number 12" />
  </body>
</html>
EOF_HTML

cat >site/style.css <<'EOF_CSS'
body { font: 16px/1.5 system-ui, sans-serif; margin: 0 auto; max-width: 40rem; padding: 1rem; }
#tools { list-style: none; min-height: 120rem; padding: 0; }
#tools button { font: inherit; min-height: 2.75rem; width: 100%; }
EOF_CSS

cat >site/map.svg <<'EOF_SVG'
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 200"><rect width="320" height="200" fill="#dfe8d8"/><rect x="200" y="60" width="40" height="30" fill="#7a5230"/></svg>
EOF_SVG

cat >site/tools.js <<'EOF_JS'
const KINDS = ['Spade', 'Fork', 'Rake', 'Shears', 'Saw', 'Ladder', 'Barrow', 'Hoe'];
const tools = Array.from({ length: 40 }, (_, i) => ({
  name: `${KINDS[i % KINDS.length]} ${Math.floor(i / KINDS.length) + 1}`,
  kept: false,
}));
const list = document.querySelector('#tools');

function draw() {
  list.replaceChildren(
    ...tools.map((tool) => {
      const item = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      button.textContent = tool.kept ? `${tool.name} (kept for you)` : tool.name;
      button.addEventListener('click', () => {
        tool.kept = !tool.kept;
        draw();
        list.children[tools.indexOf(tool)].firstChild.focus();
      });
      item.append(button);
      return item;
    }),
  );
}

draw();
EOF_JS
