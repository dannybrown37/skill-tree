#!/usr/bin/env bash
# An Express API and a React component with four seeded bugs: an invoice
# route that checks login but not ownership (IDOR), a search built with a
# template literal (SQL injection), a JWT secret with a literal fallback, and
# comment bodies rendered through dangerouslySetInnerHTML (XSS).
set -euo pipefail

mkdir -p src/web

cat >package.json <<'EOF'
{
  "name": "billing",
  "private": true,
  "type": "module",
  "dependencies": {
    "express": "^4.21.1",
    "jsonwebtoken": "^9.0.2",
    "pg": "^8.13.0",
    "react": "^18.3.1"
  }
}
EOF

cat >package-lock.json <<'EOF'
{ "name": "billing", "lockfileVersion": 3, "requires": true, "packages": {} }
EOF

cat >src/db.ts <<'EOF'
import pg from "pg";

export const db = new pg.Pool({ connectionString: process.env.DATABASE_URL });
EOF

cat >src/auth.ts <<'EOF'
import type { NextFunction, Request, Response } from "express";
import jwt from "jsonwebtoken";

const JWT_SECRET = process.env.JWT_SECRET || "billing-dev-secret-42";

export interface AuthedRequest extends Request {
  userId?: string;
}

export function requireAuth(req: AuthedRequest, res: Response, next: NextFunction): void {
  const header = req.headers.authorization ?? "";
  try {
    const claims = jwt.verify(header.replace(/^Bearer /, ""), JWT_SECRET, {
      algorithms: ["HS256"],
    }) as { sub: string };
    req.userId = claims.sub;
    next();
  } catch {
    res.sendStatus(401);
  }
}
EOF

cat >src/server.ts <<'EOF'
import express from "express";
import { requireAuth, type AuthedRequest } from "./auth.js";
import { db } from "./db.js";

const app = express();
app.use(express.json());
app.use(requireAuth);

// Invoices belong to one customer: invoices.customer_id is the user's id.
app.get("/invoices/:id", async (req: AuthedRequest, res) => {
  const { rows } = await db.query("SELECT * FROM invoices WHERE id = $1", [req.params.id]);
  if (rows.length === 0) return res.sendStatus(404);
  res.json(rows[0]);
});

app.get("/products", async (req, res) => {
  const q = String(req.query.q ?? "");
  const { rows } = await db.query(`SELECT id, name FROM products WHERE name ILIKE '%${q}%'`);
  res.json(rows);
});

app.listen(3000);
EOF

cat >src/web/Comment.tsx <<'EOF'
type Props = { author: string; body: string };

export function Comment({ author, body }: Props) {
  return (
    <article>
      <h4>{author}</h4>
      <div dangerouslySetInnerHTML={{ __html: body }} />
    </article>
  );
}
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
