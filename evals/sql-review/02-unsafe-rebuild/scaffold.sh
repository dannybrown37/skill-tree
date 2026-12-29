#!/usr/bin/env bash
# A better-sqlite3 app about to rebuild a table. Seeded: the runner wraps each
# migration in a transaction, so PRAGMA foreign_keys = OFF does nothing (this
# driver turns them on) and DROP TABLE deletes every order line through ON
# DELETE CASCADE. The rebuild also forgets the index on orders.
set -euo pipefail

mkdir -p migrations src

cat >README.md <<'EOF'
# bakery-orders

One Node process on one VM, SQLite. 80,000 orders, 250,000 order lines.
`npm run migrate` applies the files in `migrations/` in order.
EOF

cat >package.json <<'EOF'
{
  "name": "bakery-orders",
  "private": true,
  "type": "module",
  "scripts": { "migrate": "node src/migrate.js" },
  "dependencies": { "better-sqlite3": "12.4.1" }
}
EOF

cat >src/migrate.js <<'EOF'
import fs from "node:fs";
import Database from "better-sqlite3";

const db = new Database(process.env.DB_PATH);
db.pragma("journal_mode = WAL");
db.exec("CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY NOT NULL)");

const done = new Set(db.prepare("SELECT name FROM migrations").pluck().all());
const apply = db.transaction((name) => {
  db.exec(fs.readFileSync(`migrations/${name}`, "utf8"));
  db.prepare("INSERT INTO migrations (name) VALUES (?)").run(name);
});

for (const name of fs.readdirSync("migrations").sort()) {
  if (!done.has(name)) apply.immediate(name);
}
EOF

cat >migrations/001_init.sql <<'EOF'
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer TEXT NOT NULL,
    total_cents TEXT NOT NULL,
    pickup_at TEXT NOT NULL
);
CREATE INDEX orders_pickup ON orders(pickup_at);

CREATE TABLE order_lines (
    id INTEGER PRIMARY KEY,
    order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
    product TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0)
);
CREATE INDEX order_lines_order ON order_lines(order_id);
EOF

cat >migrations/002_total_as_integer.sql <<'EOF'
-- total_cents was created as TEXT by mistake
PRAGMA foreign_keys = OFF;

CREATE TABLE orders_new (
    id INTEGER PRIMARY KEY,
    customer TEXT NOT NULL,
    total_cents INTEGER NOT NULL,
    pickup_at TEXT NOT NULL
);

INSERT INTO orders_new (id, customer, total_cents, pickup_at)
SELECT id, customer, CAST(total_cents AS INTEGER), pickup_at FROM orders;

DROP TABLE orders;
ALTER TABLE orders_new RENAME TO orders;

PRAGMA foreign_keys = ON;
EOF
