#!/usr/bin/env bash
# main holds a Hono-style service with one old wart in a file the branch
# never touches (an MD5 helper). The feature branch adds a thumbnail route
# that shells out with a template literal: command injection, in the diff.
set -euo pipefail

commit() {
    git -c user.name=eval -c user.email=eval@example.invalid add -A
    git -c user.name=eval -c user.email=eval@example.invalid commit -qm "$1"
}

mkdir -p src

cat >package.json <<'EOF'
{
  "name": "media",
  "private": true,
  "type": "module",
  "dependencies": { "hono": "^4.6.5" }
}
EOF

cat >package-lock.json <<'EOF'
{ "name": "media", "lockfileVersion": 3, "requires": true, "packages": {} }
EOF

cat >src/legacy.ts <<'EOF'
import { createHash } from "node:crypto";

// Cache-busting fingerprint for static asset URLs.
export function fingerprint(content: string): string {
  return createHash("md5").update(content).digest("hex").slice(0, 8);
}
EOF

cat >src/app.ts <<'EOF'
import { Hono } from "hono";
import { bearerAuth } from "hono/bearer-auth";

export const app = new Hono();
app.use("/api/*", bearerAuth({ verifyToken: async (t) => t === process.env.API_TOKEN }));
app.get("/api/health", (c) => c.text("ok"));
EOF

git init -q -b main
commit 'chore: init'
git checkout -qb feat/thumbnails

cat >src/thumbnails.ts <<'EOF'
import { exec } from "node:child_process";
import { promisify } from "node:util";
import { app } from "./app.js";

const run = promisify(exec);

app.post("/api/thumbnails", async (c) => {
  const { file, width } = await c.req.json<{ file: string; width: number }>();
  await run(`convert uploads/${file} -resize ${width} thumbs/${file}`);
  return c.json({ thumbnail: `thumbs/${file}` });
});
EOF

commit 'feat: thumbnail endpoint'
