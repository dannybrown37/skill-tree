#!/usr/bin/env bash
# A seed catalogue in plain HTML and JS. Seeded: fitNames() writes a style and
# reads a size for each row, so each key lays out the page once per row. Bait:
# a filter that looks at all rows, a big deferred script and a plain server
# with no compression. None of them is why typing freezes.
set -euo pipefail

bash "$(dirname -- "${BASH_SOURCE[0]}")/../fixtures/chrome.sh"

mkdir -p site

cat >README.md <<'EOF_README'
# seed-catalogue

A public list of about 300 garden seeds. No build step: `site/` is what the
host serves (Netlify, which compresses and caches it).

    python3 -m http.server 4173 -d site
EOF_README

cat >site/index.html <<'EOF_HTML'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Seed catalogue</title>
    <link rel="stylesheet" href="style.css" />
    <script src="seeds.js" defer></script>
    <script src="catalogue.js" defer></script>
  </head>
  <body>
    <h1>Seed catalogue</h1>
    <label>Find a seed <input id="find" type="search" autocomplete="off" /></label>
    <p id="count"></p>
    <ul id="list"></ul>
  </body>
</html>
EOF_HTML

cat >site/style.css <<'EOF_CSS'
body { font: 16px/1.5 system-ui, sans-serif; margin: 1rem; }
#list { list-style: none; padding: 0; }
#list li { display: flex; flex-wrap: wrap; gap: 0.5rem; padding: 0.5rem 0; }
.name { font-weight: 600; max-width: 12rem; white-space: nowrap; }
EOF_CSS

cat >site/catalogue.js <<'EOF_JS'
const list = document.querySelector('#list');
const count = document.querySelector('#count');
const find = document.querySelector('#find');
const dates = new Intl.DateTimeFormat('en-GB', { month: 'long' });

function matches(seed, words) {
  const text = `${seed.name} ${seed.kind}`.toLowerCase();
  return words.every((word) => text.includes(word));
}

function row(seed) {
  const item = document.createElement('li');
  const name = document.createElement('span');
  name.className = 'name';
  name.textContent = seed.name;
  const kind = document.createElement('span');
  kind.textContent = seed.kind;
  const sow = document.createElement('span');
  sow.textContent = `Sow in ${dates.format(new Date(2026, seed.month, 1))}`;
  item.append(name, kind, sow);
  return item;
}

function fitNames() {
  for (const name of list.querySelectorAll('.name')) {
    name.style.fontSize = '16px';
    if (name.scrollWidth > name.parentElement.clientWidth / 2) {
      name.style.fontSize = '13px';
    }
  }
}

function show() {
  const words = find.value.toLowerCase().split(/\s+/).filter(Boolean);
  const found = window.SEEDS.filter((seed) => matches(seed, words));
  list.replaceChildren(...found.map(row));
  count.textContent = `${found.length} seeds`;
  fitNames();
}

find.addEventListener('input', show);
show();
EOF_JS

python3 - <<'EOF_PY'
import json
from pathlib import Path

COLOURS = ['Red', 'Golden', 'Early', 'Giant', 'Dwarf', 'Winter', 'Striped', 'Sweet']
PLANTS = ['bean', 'carrot', 'kale', 'leek', 'pea', 'radish', 'squash', 'tomato', 'turnip', 'beetroot']
KINDS = ['vegetable', 'heritage vegetable', 'organic vegetable']
seeds = [
    {
        'name': f'{COLOURS[i % 8]} {PLANTS[i % 10]} no. {i}',
        'kind': KINDS[i % 3],
        'month': i % 12,
        'notes': f'Keep moist and thin to {5 + i % 30} cm. ' * 3,
    }
    for i in range(300)
]
Path('site/seeds.js').write_text(f'window.SEEDS = {json.dumps(seeds)};\n')
EOF_PY
