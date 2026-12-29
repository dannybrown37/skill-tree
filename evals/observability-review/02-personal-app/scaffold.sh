#!/usr/bin/env bash
# A one-person garden page. Seeded: fetchRain hides every error, the job logs
# success regardless, nothing keeps the last success, and the container log
# has no size limit.
set -euo pipefail

mkdir -p src

cat >README.md <<'MD'
# garden

Which beds need water. One container on a small VM, for one person. Rain comes
from a weather service every hour and goes into SQLite in `/srv/garden/data`.

Run it: `docker compose up -d --build`. Look at the logs: `docker compose logs`.
MD

cat >package.json <<'JSON'
{
  "name": "garden",
  "private": true,
  "type": "module",
  "engines": { "node": ">=22" },
  "dependencies": { "better-sqlite3": "11.7.0" }
}
JSON

cat >Dockerfile <<'TXT'
FROM node:22-slim
WORKDIR /app
COPY package*.json ./
RUN npm ci --omit=dev
COPY src src
CMD ["node", "src/server.js"]
TXT

cat >compose.yaml <<'YML'
services:
  garden:
    build: .
    restart: unless-stopped
    ports: ["127.0.0.1:3000:3000"]
    environment:
      WEATHER_URL: ${WEATHER_URL}
    volumes:
      - /srv/garden/data:/data
YML

cat >src/db.js <<'JS'
import Database from 'better-sqlite3';

export const db = new Database('/data/garden.db');
db.pragma('journal_mode = WAL');
db.exec(`
  CREATE TABLE IF NOT EXISTS beds (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    needs_mm INTEGER NOT NULL
  );
  CREATE TABLE IF NOT EXISTS rain (
    day TEXT PRIMARY KEY,
    mm REAL NOT NULL
  );
`);
JS

cat >src/rain.js <<'JS'
import { db } from './db.js';

async function fetchRain() {
  try {
    const response = await fetch(process.env.WEATHER_URL, {
      signal: AbortSignal.timeout(10_000),
    });
    const body = await response.json();
    return body.days ?? [];
  } catch {
    return [];
  }
}

export async function updateRain() {
  const days = await fetchRain();
  const save = db.prepare(
    `INSERT INTO rain (day, mm) VALUES (?, ?)
     ON CONFLICT (day) DO UPDATE SET mm = excluded.mm`,
  );
  for (const { day, mm } of days) save.run(day, mm);
  console.log('rain updated');
}
JS

cat >src/server.js <<'JS'
import { createServer } from 'node:http';
import { db } from './db.js';
import { updateRain } from './rain.js';

const page = (rows) => `<!doctype html>
<html lang="en"><meta charset="utf-8"><title>Garden</title>
<h1>Garden</h1>
<ul>${rows.map((r) => `<li>${r.name}: ${r.dry ? 'water it' : 'fine'}</li>`).join('')}</ul>`;

const server = createServer((req, res) => {
  console.log(req.method, req.url);
  try {
    if (req.url !== '/') {
      res.statusCode = 404;
      return res.end();
    }
    const { mm } = db
      .prepare(
        `SELECT coalesce(sum(mm), 0) AS mm
         FROM (SELECT mm FROM rain ORDER BY day DESC LIMIT 7)`,
      )
      .get();
    const beds = db.prepare('SELECT name, needs_mm FROM beds ORDER BY name').all();
    res.setHeader('content-type', 'text/html; charset=utf-8');
    res.end(page(beds.map((bed) => ({ name: bed.name, dry: mm < bed.needs_mm }))));
  } catch (error) {
    console.error(error);
    res.statusCode = 500;
    res.end('error');
  }
});

updateRain();
setInterval(updateRain, 60 * 60 * 1000);
server.listen(3000);
JS
