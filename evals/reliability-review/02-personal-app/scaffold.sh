#!/usr/bin/env bash
# A two-person notes app on one VM. Seeded: backup.sh copies the live WAL
# database with cp onto the same disk, nothing describes a restore, and the
# reminder job has an empty catch.
set -euo pipefail

mkdir -p src deploy

cat >README.md <<'EOF'
# notes

Notes and reminders for two people. One Node process on a small VM, SQLite
in `/srv/notes/notes.db`. Photos are not stored, text only.

Deploy: `deploy/deploy.sh`. It keeps the previous build; go back with
`deploy/deploy.sh --previous`.
EOF

cat >package.json <<'EOF'
{
  "name": "notes",
  "private": true,
  "type": "module",
  "engines": { "node": ">=22" },
  "dependencies": { "better-sqlite3": "11.7.0" }
}
EOF

cat >deploy/notes.service <<'EOF'
[Unit]
Description=notes

[Service]
WorkingDirectory=/srv/notes/current
ExecStart=/usr/bin/node src/server.js
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF

cat >deploy/crontab <<'EOF'
0 3 * * * /srv/notes/current/deploy/backup.sh
EOF

cat >deploy/backup.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
mkdir -p /srv/notes/backups
cp /srv/notes/notes.db "/srv/notes/backups/notes-$(date +%F).db"
find /srv/notes/backups -name 'notes-*.db' -mtime +7 -delete
EOF

cat >deploy/deploy.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
cd /srv/notes
if [[ "${1:-}" == "--previous" ]]; then
    ln -sfn "$(readlink previous)" current
else
    release="releases/$(date +%Y%m%d%H%M%S)"
    git clone --depth 1 /srv/git/notes.git "$release"
    npm ci --omit=dev --prefix "$release"
    ln -sfn "$(readlink current)" previous
    ln -sfn "$release" current
fi
sudo systemctl restart notes
curl --fail --silent --max-time 5 --retry 5 --retry-connrefused http://127.0.0.1:3000/health
EOF
chmod +x deploy/*.sh

cat >src/db.js <<'EOF'
import Database from 'better-sqlite3';

export const db = new Database('/srv/notes/notes.db');
db.pragma('journal_mode = WAL');
db.pragma('busy_timeout = 2000');
db.exec(`
  CREATE TABLE IF NOT EXISTS notes (
    id INTEGER PRIMARY KEY,
    body TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS reminders (
    id INTEGER PRIMARY KEY,
    note_id INTEGER NOT NULL REFERENCES notes (id),
    due_at TEXT NOT NULL,
    sent_at TEXT
  );
`);
EOF

cat >src/reminders.js <<'EOF'
import { db } from './db.js';

async function sendDue() {
  const due = db
    .prepare(
      `SELECT r.id, n.body FROM reminders r JOIN notes n ON n.id = r.note_id
       WHERE r.sent_at IS NULL AND r.due_at <= datetime('now') LIMIT 20`,
    )
    .all();
  for (const reminder of due) {
    const response = await fetch(process.env.PUSH_URL, {
      method: 'POST',
      body: reminder.body,
      signal: AbortSignal.timeout(5000),
    });
    if (!response.ok) throw new Error(`push failed: ${response.status}`);
    db.prepare(`UPDATE reminders SET sent_at = datetime('now') WHERE id = ?`).run(reminder.id);
  }
}

export function startReminders() {
  setInterval(async () => {
    try {
      await sendDue();
    } catch {}
  }, 60_000);
}
EOF

cat >src/server.js <<'EOF'
import { createServer } from 'node:http';
import { db } from './db.js';
import { startReminders } from './reminders.js';

const MAX_BODY = 64 * 1024;

const server = createServer(async (req, res) => {
  try {
    if (req.url === '/health') {
      db.prepare('SELECT 1').get();
      return res.end('ok');
    }
    if (req.method === 'GET' && req.url === '/notes') {
      const notes = db.prepare('SELECT * FROM notes ORDER BY id DESC LIMIT 100').all();
      res.setHeader('content-type', 'application/json');
      return res.end(JSON.stringify(notes));
    }
    if (req.method === 'POST' && req.url === '/notes') {
      let body = '';
      for await (const chunk of req) {
        body += chunk;
        if (body.length > MAX_BODY) {
          res.statusCode = 413;
          return res.end('too long');
        }
      }
      db.prepare('INSERT INTO notes (body) VALUES (?)').run(body);
      res.statusCode = 201;
      return res.end();
    }
    res.statusCode = 404;
    res.end();
  } catch (error) {
    console.error(error);
    res.statusCode = 500;
    res.end('error');
  }
});

startReminders();
server.listen(3000, '127.0.0.1');
EOF
