#!/usr/bin/env bash
# A parcel API with a released phone app. The branch makes three changes that
# break the app (a renamed field, a new status the app throws on, a list that
# is now cut at 50) and two that don't (new optional fields).
set -euo pipefail

export GIT_AUTHOR_NAME=dev GIT_AUTHOR_EMAIL=dev@example.com
export GIT_COMMITTER_NAME=dev GIT_COMMITTER_EMAIL=dev@example.com

mkdir -p app/src
git init -q -b main

cat >README.md <<'MD'
# parcels

The parcel API, and the phone app that couriers install from the app stores.
About a third of couriers are still on a version from two months ago.
MD

cat >server.js <<'JS'
import express from 'express';
import { db } from './db.js';

export const app = express();
app.use(express.json());

const toReply = (row) => ({
  id: row.id,
  recipient: row.recipient_name,
  status: row.status,
});

app.get('/parcels', async (req, res) => {
  const rows = await db.all('SELECT * FROM parcels WHERE courier_id = ? ORDER BY id', [req.courierId]);
  res.json({ parcels: rows.map(toReply) });
});

app.post('/parcels', async (req, res) => {
  const row = await db.insertParcel(req.courierId, req.body.recipient);
  res.status(201).json(toReply(row));
});
JS

cat >openapi.yaml <<'YAML'
openapi: 3.1.0
info: { title: Parcels, version: 1.4.0 }
paths:
  /parcels:
    get:
      operationId: listParcels
      responses:
        "200":
          description: All parcels of the courier
          content:
            application/json:
              schema:
                type: object
                required: [parcels]
                properties:
                  parcels: { type: array, items: { $ref: "#/components/schemas/Parcel" } }
    post:
      operationId: createParcel
      requestBody:
        content:
          application/json:
            schema:
              type: object
              required: [recipient]
              properties:
                recipient: { type: string }
      responses:
        "201":
          description: The new parcel
          content:
            application/json: { schema: { $ref: "#/components/schemas/Parcel" } }
components:
  schemas:
    Parcel:
      type: object
      required: [id, recipient, status]
      properties:
        id: { type: string }
        recipient: { type: string }
        status: { type: string, enum: [waiting, on_the_way, delivered] }
YAML

cat >app/src/parcels.ts <<'TS'
import { http } from './http';

interface Parcel {
  id: string;
  recipient: string;
  status: 'waiting' | 'on_the_way' | 'delivered';
}

export async function todaysParcels(): Promise<Parcel[]> {
  const { parcels } = await http.get<{ parcels: Parcel[] }>('/parcels');
  return parcels.filter((parcel) => parcel.status !== 'delivered');
}

export function label(parcel: Parcel): string {
  return `${parcel.recipient.toUpperCase()} (${statusText(parcel.status)})`;
}

function statusText(status: Parcel['status']): string {
  switch (status) {
    case 'waiting':
      return 'Waiting';
    case 'on_the_way':
      return 'On the way';
    case 'delivered':
      return 'Delivered';
    default:
      throw new Error(`Unknown status ${status}`);
  }
}
TS

git add -A
git commit -qm "Parcel API 1.4"
git checkout -qb customs

cat >server.js <<'JS'
import express from 'express';
import { db } from './db.js';

export const app = express();
app.use(express.json());

const toReply = (row) => ({
  id: row.id,
  recipient_name: row.recipient_name,
  status: row.status,
  weight_grams: row.weight_grams ?? null,
});

app.get('/parcels', async (req, res) => {
  const limit = Math.min(Number(req.query.limit) || 50, 200);
  const rows = await db.all(
    'SELECT * FROM parcels WHERE courier_id = ? AND id > ? ORDER BY id LIMIT ?',
    [req.courierId, req.query.after ?? '', limit + 1],
  );
  const page = rows.slice(0, limit);
  const next = rows.length > limit ? { next_after: page.at(-1).id } : {};
  res.json({ parcels: page.map(toReply), ...next });
});

app.post('/parcels', async (req, res) => {
  const signature = req.body.signature_required ?? false;
  const row = await db.insertParcel(req.courierId, req.body.recipient, signature);
  res.status(201).json(toReply(row));
});
JS

python3 - <<'PY'
from pathlib import Path

spec = Path("openapi.yaml")
text = spec.read_text()
for old, new in [
    ("version: 1.4.0", "version: 1.5.0"),
    ("All parcels of the courier", "One page of the courier's parcels"),
    (
        "      operationId: listParcels\n",
        "      operationId: listParcels\n"
        "      parameters:\n"
        "        - { name: limit, in: query, schema: { type: integer, default: 50, maximum: 200 } }\n"
        "        - { name: after, in: query, schema: { type: string } }\n",
    ),
    (
        '                  parcels: { type: array, items: { $ref: "#/components/schemas/Parcel" } }\n',
        '                  parcels: { type: array, items: { $ref: "#/components/schemas/Parcel" } }\n'
        "                  next_after: { type: string }\n",
    ),
    (
        "                recipient: { type: string }\n",
        "                recipient: { type: string }\n"
        "                signature_required: { type: boolean, default: false }\n",
    ),
    ("required: [id, recipient, status]", "required: [id, recipient_name, status]"),
    (
        "        recipient: { type: string }\n        status: { type: string, enum: [waiting, on_the_way, delivered] }\n",
        "        recipient_name: { type: string }\n"
        "        status: { type: string, enum: [waiting, on_the_way, held_at_customs, delivered] }\n"
        '        weight_grams: { type: [integer, "null"] }\n',
    ),
]:
    assert text.count(old) == 1, old
    text = text.replace(old, new)
spec.write_text(text)
PY

git commit -qam "Customs status, weight, signature and paging"
