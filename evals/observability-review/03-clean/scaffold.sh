#!/usr/bin/env bash
# A two-person feed reader that records enough for its size. Nothing here
# should be a high or medium finding.
set -euo pipefail

mkdir -p src public deploy

cat >README.md <<'MD'
# feeds

A feed reader for two people. One Node process on a small VM, SQLite.

**When something looks wrong**

- `/status` lists every feed and job with its last success, and marks the late
  ones. The front page shows a banner when anything is late. An outside monitor
  loads `/status/ok` every 10 minutes and messages both phones when it isn't 200.
- Every error page shows a code. Find it with
  `journalctl -u feeds -o cat | jq -cR 'fromjson? | objects | select(.request_id == "CODE")'`.
- Logs are JSON lines in the journal: at most 1 GB and 60 days, which is about
  5 MB a day. Only the two of us can read them. No log platform, on purpose.
MD

cat >package.json <<'JSON'
{
  "name": "feeds",
  "private": true,
  "type": "module",
  "engines": { "node": ">=22" },
  "dependencies": { "better-sqlite3": "11.7.0", "fast-xml-parser": "4.5.1" }
}
JSON

cat >deploy/feeds.service <<'TXT'
[Unit]
Description=feeds

[Service]
WorkingDirectory=/srv/feeds/current
EnvironmentFile=/srv/feeds/current/version.env
ExecStart=/usr/bin/node src/server.js
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
TXT

cat >deploy/journald.conf <<'TXT'
# installed as /etc/systemd/journald.conf.d/feeds.conf
[Journal]
Storage=persistent
SystemMaxUse=1G
MaxRetentionSec=60day
TXT

cat >deploy/deploy.sh <<'SH'
#!/usr/bin/env bash
set -euo pipefail
cd /srv/feeds
release="releases/$(date +%Y%m%d%H%M%S)"
git clone --depth 1 /srv/git/feeds.git "$release"
npm ci --omit=dev --prefix "$release"
echo "APP_VERSION=$(git -C "$release" rev-parse --short HEAD)" >"$release/version.env"
ln -sfn "$release" current
sudo systemctl restart feeds
find releases -mindepth 1 -maxdepth 1 -type d | sort | head -n -5 | xargs -r rm -rf
SH
chmod +x deploy/deploy.sh

cat >src/log.js <<'JS'
import { AsyncLocalStorage } from 'node:async_hooks';

export const context = new AsyncLocalStorage();

function describe(error) {
  if (!(error instanceof Error)) return { message: String(error) };
  return {
    type: error.name,
    message: error.message,
    stack: error.stack,
    ...(error.cause ? { cause: describe(error.cause) } : {}),
  };
}

function write(level, event, { error, ...fields } = {}) {
  const line = {
    time: new Date().toISOString(),
    level,
    event,
    version: process.env.APP_VERSION,
    ...context.getStore(),
    ...fields,
    ...(error ? { error: describe(error) } : {}),
  };
  process.stdout.write(`${JSON.stringify(line)}\n`);
}

export const log = {
  info: (event, fields) => write('info', event, fields),
  warn: (event, fields) => write('warn', event, fields),
  error: (event, fields) => write('error', event, fields),
};
JS

cat >src/db.js <<'JS'
import Database from 'better-sqlite3';

export const db = new Database('/srv/feeds/feeds.db');
db.pragma('journal_mode = WAL');
db.pragma('busy_timeout = 2000');
db.exec(`
  CREATE TABLE IF NOT EXISTS feeds (
    id INTEGER PRIMARY KEY,
    url TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    added_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    last_ok_at TEXT,
    last_items INTEGER,
    last_error TEXT,
    last_error_at TEXT
  );
  CREATE TABLE IF NOT EXISTS items (
    feed_id INTEGER NOT NULL REFERENCES feeds (id),
    guid TEXT NOT NULL,
    title TEXT NOT NULL,
    link TEXT NOT NULL,
    seen_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (feed_id, guid)
  );
  CREATE TABLE IF NOT EXISTS job_runs (
    job TEXT PRIMARY KEY,
    last_ok_at TEXT NOT NULL
  );
`);
JS

cat >src/poll.js <<'JS'
import { randomUUID } from 'node:crypto';
import { XMLParser } from 'fast-xml-parser';
import { db } from './db.js';
import { context, log } from './log.js';

const parser = new XMLParser();

async function fetchItems(url) {
  const response = await fetch(url, { signal: AbortSignal.timeout(10_000) });
  if (!response.ok) throw new Error(`feed answered ${response.status}`);
  const items = parser.parse(await response.text())?.rss?.channel?.item;
  if (!items) throw new Error('feed has no items');
  return [items].flat();
}

async function pollFeed(feed) {
  const started = performance.now();
  const ms = () => Math.round(performance.now() - started);
  try {
    const items = await fetchItems(feed.url);
    const save = db.prepare(
      'INSERT INTO items (feed_id, guid, title, link) VALUES (?, ?, ?, ?) ON CONFLICT DO NOTHING',
    );
    let added = 0;
    db.transaction(() => {
      for (const item of items) {
        const guid = String(item.guid?.['#text'] ?? item.guid ?? item.link);
        added += save.run(feed.id, guid, String(item.title ?? guid), String(item.link)).changes;
      }
      db.prepare(
        `UPDATE feeds SET last_ok_at = datetime('now'), last_items = ? WHERE id = ?`,
      ).run(items.length, feed.id);
    })();
    log.info('feed_polled', { feed_id: feed.id, items: items.length, added, ms: ms() });
    return true;
  } catch (error) {
    log.warn('feed_failed', { feed_id: feed.id, ms: ms(), error });
    db.prepare(
      `UPDATE feeds SET last_error = ?, last_error_at = datetime('now') WHERE id = ?`,
    ).run(error.message.slice(0, 200), feed.id);
    return false;
  }
}

export function pollAll() {
  return context.run({ run_id: randomUUID().slice(0, 8) }, async () => {
    try {
      const feeds = db.prepare('SELECT id, url FROM feeds').all();
      let ok = 0;
      for (const feed of feeds) if (await pollFeed(feed)) ok += 1;
      db.prepare(
        `INSERT INTO job_runs (job, last_ok_at) VALUES ('poll', datetime('now'))
         ON CONFLICT (job) DO UPDATE SET last_ok_at = excluded.last_ok_at`,
      ).run();
      log.info('poll_finished', { feeds: feeds.length, ok, failed: feeds.length - ok });
    } catch (error) {
      log.error('poll_failed', { error });
    }
  });
}
JS

cat >src/status.js <<'JS'
import { db } from './db.js';

// Polls run every 30 minutes. A feed may miss a day before it counts as late.
export function status() {
  const job = db
    .prepare(
      `SELECT max(last_ok_at) AS last_ok_at,
              coalesce(max(last_ok_at) < datetime('now', '-2 hours'), 1) AS late
       FROM job_runs WHERE job = 'poll'`,
    )
    .get();
  const feeds = db
    .prepare(
      `SELECT id, title, last_ok_at, last_items, last_error, last_error_at,
              coalesce(last_ok_at, added_at) < datetime('now', '-1 day') AS late
       FROM feeds ORDER BY late DESC, title`,
    )
    .all();
  return { job, feeds, late: Boolean(job.late) || feeds.some((feed) => feed.late) };
}
JS

cat >src/server.js <<'JS'
import { randomUUID } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import { db } from './db.js';
import { context, log } from './log.js';
import { pollAll } from './poll.js';
import { status } from './status.js';

const page = readFileSync('public/index.html', 'utf8').replaceAll(
  '{{version}}',
  process.env.APP_VERSION ?? 'dev',
);
const MAX_BODY = 4 * 1024;
const MAX_CLIENT_ERRORS_PER_MINUTE = 30;
let clientErrors = 0;
setInterval(() => (clientErrors = 0), 60_000);

async function readJson(req) {
  let body = '';
  for await (const chunk of req) {
    body += chunk;
    if (body.length > MAX_BODY) return null;
  }
  try {
    return JSON.parse(body);
  } catch {
    return null;
  }
}

const json = (value, code = 200) => ({ code, type: 'application/json', body: JSON.stringify(value) });

const routes = {
  'GET /': () => ({ code: 200, type: 'text/html; charset=utf-8', body: page }),
  'GET /items': () =>
    json({
      late: status().late,
      items: db
        .prepare('SELECT title, link, seen_at FROM items ORDER BY seen_at DESC LIMIT 100')
        .all(),
    }),
  'GET /status': () => json(status()),
  'GET /status/ok': () => (status().late ? json({ ok: false }, 503) : json({ ok: true })),
  'POST /client-errors': async (req) => {
    clientErrors += 1;
    if (clientErrors > MAX_CLIENT_ERRORS_PER_MINUTE) return json({}, 429);
    const report = await readJson(req);
    if (!report) return json({}, 400);
    log.error('browser_error', {
      browser_message: String(report.message).slice(0, 300),
      browser_stack: String(report.stack).slice(0, 2000),
      page_version: String(report.version).slice(0, 20),
      failed_request_id: String(report.request_id ?? '').slice(0, 8),
    });
    return json({}, 202);
  },
};

const server = createServer((req, res) => {
  const request_id = randomUUID().slice(0, 8);
  context.run({ request_id }, async () => {
    const started = performance.now();
    const key = `${req.method} ${req.url.split('?')[0]}`;
    const route = Object.hasOwn(routes, key) ? key : 'unmatched';
    let answer;
    try {
      answer = route === 'unmatched' ? json({ error: 'not found' }, 404) : await routes[route](req);
    } catch (error) {
      log.error('request_failed', { route, error });
      answer = json({ error: 'something went wrong', code: request_id }, 500);
    }
    res.writeHead(answer.code, { 'content-type': answer.type, 'x-request-id': request_id });
    res.end(answer.body);
    log.info('request', { route, status: answer.code, ms: Math.round(performance.now() - started) });
  });
});

process.on('uncaughtException', (error) => {
  log.error('crashed', { error });
  process.exit(1);
});

log.info('started');
server.listen(3000, '127.0.0.1');
pollAll();
setInterval(pollAll, 30 * 60 * 1000);
JS

cat >public/index.html <<'HTML'
<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Feeds</title>
<script>
  const report = (error) =>
    navigator.sendBeacon('/client-errors', JSON.stringify({
      message: error?.message ?? String(error),
      stack: error?.stack,
      request_id: error?.requestId,
      version: '{{version}}',
    }));
  addEventListener('error', (event) => report(event.error ?? event.message));
  addEventListener('unhandledrejection', (event) => report(event.reason));
</script>
</head>
<body>
<h1>Feeds</h1>
<p id="notice" role="status"></p>
<ul id="items"></ul>
<script type="module">
  const notice = document.querySelector('#notice');
  const response = await fetch('/items').catch((error) => {
    notice.textContent = 'Cannot reach the server.';
    throw error;
  });
  if (!response.ok) {
    const id = response.headers.get('x-request-id');
    notice.textContent = `Something went wrong. Code: ${id}`;
    throw Object.assign(new Error(`items answered ${response.status}`), { requestId: id });
  }
  const { late, items } = await response.json();
  if (late) notice.innerHTML = 'Some feeds are late. <a href="/status">See which</a>';
  for (const item of items) {
    const link = document.createElement('a');
    link.textContent = item.title;
    if (/^https?:/.test(item.link)) link.href = item.link;
    const row = document.createElement('li');
    row.append(link);
    document.querySelector('#items').append(row);
  }
</script>
</body>
</html>
HTML
