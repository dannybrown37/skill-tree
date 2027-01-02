#!/usr/bin/env bash
# A bakery home page. Seeded: the hero picture is small, but it is hidden in
# data-src until a script at the end of a slow chain sets it, and a plain
# script in <head> blocks the first paint. Squeezing the picture, which is
# what the user asks about, would save next to nothing.
set -euo pipefail

bash "$(dirname -- "${BASH_SOURCE[0]}")/../fixtures/chrome.sh"

mkdir -p site

cat >README.md <<'EOF_README'
# bakery

One page, no build step, no framework. Serve `site/`:

    python3 -m http.server 4173 -d site
EOF_README

cat >site/index.html <<'EOF_HTML'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="utf-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1" />
    <title>Mill Lane Bakery</title>
    <link rel="stylesheet" href="style.css" />
    <script src="slideshow.js"></script>
  </head>
  <body>
    <h1>Mill Lane Bakery</h1>
    <img class="hero" data-src="hero.svg" width="800" height="600" alt="Loaves on a rack" />
    <p>Open Tuesday to Saturday, 7 to 2.</p>
    <script src="reveal.js"></script>
  </body>
</html>
EOF_HTML

cat >site/style.css <<'EOF_CSS'
body { font: 18px/1.5 Georgia, serif; margin: 0 auto; max-width: 50rem; padding: 1rem; }
.hero { width: 100%; height: auto; }
EOF_CSS

cat >site/reveal.js <<'EOF_JS'
for (const picture of document.querySelectorAll('img[data-src]')) {
  picture.src = picture.dataset.src;
}
EOF_JS

python3 - <<'EOF_PY'
import random
from pathlib import Path

random.seed(7)
loaves = ''.join(
    f'<ellipse cx="{random.randint(0, 800)}" cy="{random.randint(0, 600)}"'
    f' rx="{random.randint(20, 70)}" ry="{random.randint(10, 40)}"'
    f' fill="#{random.randint(0x905020, 0xD0A060):06x}"/>'
    for _ in range(350)
)
Path('site/hero.svg').write_text(
    '<svg xmlns="http://www.w3.org/2000/svg" width="800" height="600"'
    f' viewBox="0 0 800 600"><rect width="800" height="600" fill="#f3e3c8"/>{loaves}</svg>\n',
)
slides = '\n'.join(
    f"effects['{name}-{i}'] = (at) => ({{ x: {random.random():.6f} * at, y: {random.random():.6f} * at }});"
    for i in range(1000)
    for name in ('fade', 'slide', 'zoom', 'turn')
)
Path('site/slideshow.js').write_text(
    '// Slideshow for the old home page.\nconst effects = {};\n'
    f'{slides}\nfunction startSlideshow(name) {{ return effects[name]; }}\n',
)
EOF_PY
