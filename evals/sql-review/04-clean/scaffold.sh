#!/usr/bin/env bash
# Control: a small reading-list app done well. Bait that is not a fault:
# better-sqlite3 turns foreign keys on and waits 5 s by default, so no pragma
# sets them; tags load in an indexed N+1 loop, which SQLite handles well.
set -euo pipefail

mkdir -p src

cat >README.md <<'EOF'
# reading-list

Two people, one Node process on one VM, SQLite on the local disk. About
4,000 links and 9,000 tags; it grows by a few links a day.
EOF

cat >package.json <<'EOF'
{
  "name": "reading-list",
  "private": true,
  "type": "module",
  "dependencies": { "better-sqlite3": "12.10.1" }
}
EOF

cat >schema.sql <<'EOF'
CREATE TABLE links (
    id INTEGER PRIMARY KEY,
    url TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    added_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
) STRICT;
CREATE INDEX links_added ON links(added_at, id);

CREATE TABLE link_tags (
    link_id INTEGER NOT NULL REFERENCES links(id) ON DELETE CASCADE,
    tag TEXT NOT NULL,
    PRIMARY KEY (link_id, tag)
) STRICT, WITHOUT ROWID;
CREATE INDEX link_tags_tag ON link_tags(tag, link_id);
EOF

cat >src/db.js <<'EOF'
import Database from "better-sqlite3";

export function open(path) {
  const db = new Database(path);
  db.pragma("journal_mode = WAL");
  return db;
}
EOF

cat >src/links.js <<'EOF'
export function links(db) {
  const page = db.prepare(`
    SELECT id, url, title, added_at FROM links
    WHERE (added_at, id) < (?, ?)
    ORDER BY added_at DESC, id DESC LIMIT 30`);
  const tags = db.prepare("SELECT tag FROM link_tags WHERE link_id = ? ORDER BY tag").pluck();
  const byTag = db.prepare(`
    SELECT l.id, l.url, l.title FROM link_tags t JOIN links l ON l.id = t.link_id
    WHERE t.tag = ? ORDER BY t.link_id DESC LIMIT 30`);
  const insert = db.prepare(`
    INSERT INTO links (url, title) VALUES (?, ?)
    ON CONFLICT (url) DO UPDATE SET title = excluded.title RETURNING id`);
  const addTag = db.prepare(
    "INSERT INTO link_tags (link_id, tag) VALUES (?, ?) ON CONFLICT DO NOTHING",
  );

  const add = db.transaction((url, title, names) => {
    const { id } = insert.get(url, title);
    for (const name of names) addTag.run(id, name);
    return id;
  });

  return {
    add: (url, title, names) => add.immediate(url, title, names),
    byTag: (tag) => byTag.all(tag),
    page: (before = { added_at: "9999", id: 0 }) =>
      page.all(before.added_at, before.id).map((link) => ({ ...link, tags: tags.all(link.id) })),
  };
}
EOF
