#!/usr/bin/env bash
# An invoice app where the id in the URL is the only check. Sign-up is open.
set -euo pipefail

cat >README.md <<'EOT'
# paperbell

Invoices for freelance music teachers. A public website, open to everyone.
Each invoice holds the pupil's name, home address, health notes the teacher
needs, and bank details. Invoice numbers count up from 1.
EOT

cat >signup.py <<'EOT'
from flask import Blueprint, request, session

from db import users

bp = Blueprint("signup", __name__)


@bp.post("/signup")
def signup():
    """Anyone can make an account; no email check, no approval."""
    user = users.create(request.form["email"], request.form["password"])
    session["user_id"] = user.id
    return {"id": user.id}, 201
EOT

cat >invoices.py <<'EOT'
from flask import Blueprint, abort, session

from db import invoices

bp = Blueprint("invoices", __name__)


@bp.get("/invoices/<int:number>")
def show_invoice(number: int):
    if "user_id" not in session:
        abort(401)
    invoice = invoices.get(number)
    if invoice is None:
        abort(404)
    return invoice.as_dict()
EOT

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm "feat: first version"
