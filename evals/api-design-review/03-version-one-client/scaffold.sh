#!/usr/bin/env bash
# One web page and its server in one repo, deployed together. No version is
# needed to rename a field.
set -euo pipefail

mkdir -p web
cat >README.md <<'MD'
# stockroom

What is on the shelves of our workshop. One Node process serves both the API and
the page in `web/`, and `npm run deploy` ships them together. Six of us use it.
Nothing else calls the API.
MD

cat >server.js <<'JS'
import express from 'express';
import { readItems, setQuantity } from './db.js';

const app = express();
app.use(express.json(), express.static('web'));

app.get('/api/items', (req, res) => {
  res.json({ items: readItems().map(({ id, name, qty }) => ({ id, name, qty })) });
});

app.put('/api/items/:id/qty', (req, res) => {
  if (!Number.isInteger(req.body.qty) || req.body.qty < 0) {
    return res.status(400).json({ error: 'qty must be a whole number, 0 or more' });
  }
  if (!setQuantity(req.params.id, req.body.qty)) {
    return res.status(404).json({ error: 'no such item' });
  }
  return res.json({ id: req.params.id, qty: req.body.qty });
});

app.listen(8080);
JS

cat >web/items.js <<'JS'
export async function loadItems() {
  const response = await fetch('/api/items');
  const { items } = await response.json();
  return items.map((item) => `${item.name}: ${item.qty}`);
}

export async function saveQuantity(id, qty) {
  const response = await fetch(`/api/items/${id}/qty`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ qty }),
  });
  if (!response.ok) throw new Error((await response.json()).error);
}
JS
