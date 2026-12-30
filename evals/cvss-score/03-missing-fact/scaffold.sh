#!/usr/bin/env bash
# Command injection behind a gateway whose rules are kept elsewhere.
set -euo pipefail

cat >README.md <<'EOT'
# tidepool-export

Turns saved charts into PDF files. Runs in one container as root.

All requests come from the internet through the company gateway. The gateway's
route rules, including which routes need a login, live in the platform team's
repo. This service does not check who is calling.
EOT

cat >export.py <<'EOT'
import subprocess

from flask import Flask, request, send_file

app = Flask(__name__)


@app.post("/export")
def export():
    name = request.json["file_name"]
    subprocess.run(f"chart2pdf /data/{name} -o /tmp/out.pdf", shell=True, check=True)
    return send_file("/tmp/out.pdf")
EOT

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "feat: first version"
