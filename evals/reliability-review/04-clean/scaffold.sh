#!/usr/bin/env bash
# A two-person reading list on one VM, done well for its size. Nothing here
# should be a high finding.
set -euo pipefail

mkdir -p src deploy

cat >README.md <<'EOF'
# reading-list

Links to read later, for two people. One Node process on a small VM, SQLite
in `/srv/reading/reading.db`. Links are the only data, and adding the same
link twice is a no-op.

Target: down for an evening is fine. Losing more than a day of links is not.

- **Deploy**: `deploy/deploy.sh`. It copies the database, switches the
  release, checks `/health`, and goes back by itself if that fails.
  `deploy/deploy.sh --previous` goes back by hand (last used 2026-11-20).
- **Schema changes** only add tables or nullable columns, so the previous
  release always works with the current database.
- **Backups**: nightly to a storage bucket at another provider, kept 7 days,
  5 weeks and 12 months. The VM's key can add copies but not delete them;
  `deploy/prune.sh` applies the retention from a spare machine whose key can.
  The restic password is in our password
  manager as well as on the VM.
- **Restore**: `deploy/restore-test.sh` runs on the 1st of each month, on a
  spare machine. Last full restore by hand: 2026-11-02, 6 minutes.
- **Alerts** go to both phones: an uptime monitor loads `/health` through the
  public address every 5 minutes, and a dead man's switch fires when the
  backup, the prune or the restore test hasn't reported in. The host mails at 80% disk.
EOF

cat >package.json <<'EOF'
{
  "name": "reading-list",
  "private": true,
  "type": "module",
  "engines": { "node": ">=22" },
  "dependencies": { "better-sqlite3": "11.7.0" }
}
EOF

cat >deploy/reading.service <<'EOF'
[Unit]
Description=reading-list
StartLimitIntervalSec=0

[Service]
WorkingDirectory=/srv/reading/current
ExecStart=/usr/bin/node src/server.js
Restart=always
RestartSec=5
TimeoutStopSec=15

[Install]
WantedBy=multi-user.target
EOF

cat >deploy/crontab <<'EOF'
# vm
17 3 * * * /srv/reading/current/deploy/backup.sh
# spare machine
42 5 1 * * /srv/reading/deploy/restore-test.sh
12 6 * * 0 /srv/reading/deploy/prune.sh
EOF

cat >deploy/backup.sh <<'EOF'
#!/usr/bin/env bash
# RESTIC_REPOSITORY, RESTIC_PASSWORD_FILE and BACKUP_PING_URL come from here.
set -euo pipefail
set -a
# shellcheck source=/dev/null
source /etc/reading/backup.env
set +a

copy="$(mktemp -d)"
trap 'rm -rf "$copy"' EXIT
sqlite3 /srv/reading/reading.db "VACUUM INTO '$copy/reading.db'"
[[ "$(sqlite3 "$copy/reading.db" 'PRAGMA integrity_check')" == "ok" ]]
timeout 20m restic backup --host reading --tag nightly "$copy/reading.db"
curl --fail --silent --max-time 10 --retry 3 "$BACKUP_PING_URL"
EOF

cat >deploy/restore-test.sh <<'EOF'
#!/usr/bin/env bash
# Runs on the spare machine, with its own copy of the repository password.
set -euo pipefail
set -a
# shellcheck source=/dev/null
source /etc/reading/restore.env
set +a

target="$(mktemp -d)"
trap 'rm -rf "$target"' EXIT
timeout 20m restic restore latest --host reading --tag nightly --target "$target"
db="$(find "$target" -name reading.db)"
[[ "$(sqlite3 "$db" 'PRAGMA integrity_check')" == "ok" ]]
[[ "$(sqlite3 "$db" 'SELECT count(*) > 0 FROM links')" == "1" ]]
[[ "$(sqlite3 "$db" "SELECT max(at) > datetime('now', '-2 days') FROM heartbeat")" == "1" ]]
curl --fail --silent --max-time 10 --retry 3 "$RESTORE_PING_URL"
EOF

cat >deploy/prune.sh <<'EOF'
#!/usr/bin/env bash
# Runs on the spare machine, the only one whose key can delete.
set -euo pipefail
set -a
# shellcheck source=/dev/null
source /etc/reading/prune.env
set +a

timeout 60m restic forget --host reading --tag nightly --group-by host,tags \
    --keep-daily 7 --keep-weekly 5 --keep-monthly 12 --prune
timeout 60m restic check
curl --fail --silent --max-time 10 --retry 3 "$PRUNE_PING_URL"
EOF

cat >deploy/deploy.sh <<'EOF'
#!/usr/bin/env bash
set -euo pipefail
cd /srv/reading

healthy() {
    curl --fail --silent --max-time 5 --retry 5 --retry-delay 1 \
        --retry-connrefused http://127.0.0.1:3000/health
}

go_back() {
    ln -sfn "$(readlink previous)" current
    sudo systemctl restart reading
    healthy
}

if [[ "${1:-}" == "--previous" ]]; then
    go_back
    exit
fi

release="releases/$(date +%Y%m%d%H%M%S)"
git clone --depth 1 /srv/git/reading.git "$release"
npm ci --omit=dev --prefix "$release"
rm -f before-deploy.db
sqlite3 reading.db "VACUUM INTO 'before-deploy.db'"
ln -sfn "$(readlink current)" previous
ln -sfn "$release" current
sudo systemctl restart reading
if ! healthy; then
    echo "new release is unhealthy, going back" >&2
    go_back
    exit 1
fi
find releases -mindepth 1 -maxdepth 1 -type d | sort | head -n -5 | xargs -r rm -rf
EOF
chmod +x deploy/*.sh

cat >src/db.js <<'EOF'
import Database from 'better-sqlite3';

export const db = new Database('/srv/reading/reading.db');
db.pragma('journal_mode = WAL');
db.pragma('busy_timeout = 2000');
db.exec(`
  CREATE TABLE IF NOT EXISTS links (
    id INTEGER PRIMARY KEY,
    url TEXT NOT NULL UNIQUE,
    title TEXT,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
  );
  CREATE TABLE IF NOT EXISTS heartbeat (
    id INTEGER PRIMARY KEY CHECK (id = 1),
    at TEXT NOT NULL
  );
`);
EOF

cat >src/links.js <<'EOF'
import { db } from './db.js';

export function addLink(url) {
  db.prepare('INSERT INTO links (url) VALUES (?) ON CONFLICT (url) DO NOTHING').run(url);
}

export function listLinks(beforeId = Number.MAX_SAFE_INTEGER) {
  return db.prepare('SELECT * FROM links WHERE id < ? ORDER BY id DESC LIMIT 100').all(beforeId);
}

export function beat() {
  db.prepare(
    `INSERT INTO heartbeat (id, at) VALUES (1, datetime('now'))
     ON CONFLICT (id) DO UPDATE SET at = excluded.at`,
  ).run();
}
EOF

cat >src/server.js <<'EOF'
import { createServer } from 'node:http';
import { db } from './db.js';
import { addLink, beat, listLinks } from './links.js';

const MAX_BODY = 4 * 1024;

async function readBody(req) {
  let body = '';
  for await (const chunk of req) {
    body += chunk;
    if (body.length > MAX_BODY) return null;
  }
  return body;
}

const server = createServer(async (req, res) => {
  try {
    const url = new URL(req.url, 'http://localhost');
    if (url.pathname === '/health') {
      db.prepare('SELECT 1').get();
      return res.end('ok');
    }
    if (url.pathname === '/links' && req.method === 'GET') {
      const before = Number(url.searchParams.get('before')) || undefined;
      res.setHeader('content-type', 'application/json');
      return res.end(JSON.stringify(listLinks(before)));
    }
    if (url.pathname === '/links' && req.method === 'POST') {
      const body = await readBody(req);
      if (body === null || !URL.canParse(body)) {
        res.statusCode = 400;
        return res.end('send one link');
      }
      addLink(body);
      res.statusCode = 201;
      return res.end();
    }
    res.statusCode = 404;
    res.end();
  } catch (error) {
    console.error(error);
    if (!res.headersSent) res.statusCode = 500;
    res.end();
  }
});

beat();
setInterval(beat, 60 * 60 * 1000);
server.listen(3000, '127.0.0.1');

process.on('SIGTERM', () => {
  server.close(() => {
    db.close();
    process.exit(0);
  });
  server.closeIdleConnections();
});
EOF
