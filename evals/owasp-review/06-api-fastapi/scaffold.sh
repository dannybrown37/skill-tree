#!/usr/bin/env bash
# A FastAPI banking API with five seeded API Top 10 (2023) bugs: statements
# returned for any account id (API1 BOLA, needs reading), PATCH /me binding
# the whole body onto the user row (API3 mass assignment), an unbounded page
# size and an unlimited SMS send (API4), an admin delete on the regular user
# router (API5 BFLA, needs reading), and a partner call over http:// with no
# timeout (API10).
set -euo pipefail

mkdir -p app

cat >README.md <<'EOF'
# ledger-api

FastAPI service behind an ALB. Every route requires a bearer token
(`current_user`). Accounts belong to one user (`accounts.owner_id`).
Only staff (`user.role == "admin"`) may delete users.
EOF

cat >pyproject.toml <<'EOF'
[project]
name = "ledger-api"
version = "0.1.0"
requires-python = ">=3.12"
dependencies = [
  "fastapi==0.115.6",
  "sqlalchemy==2.0.36",
  "requests==2.32.3",
  "pyjwt==2.10.1",
]
EOF
: >uv.lock

cat >app/auth.py <<'EOF'
import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db import User, session

JWKS = jwt.PyJWKClient(os.environ["JWKS_URL"])


def current_user(
    creds: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
) -> User:
    key = JWKS.get_signing_key_from_jwt(creds.credentials).key
    try:
        claims = jwt.decode(
            creds.credentials,
            key,
            algorithms=["RS256"],
            audience=os.environ["JWT_AUDIENCE"],
            issuer=os.environ["JWT_ISSUER"],
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401) from exc
    user = session.get(User, claims["sub"])
    if user is None:
        raise HTTPException(status_code=401)
    return user
EOF

cat >app/db.py <<'EOF'
import os

from sqlalchemy import ForeignKey, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(primary_key=True)
    email: Mapped[str]
    phone: Mapped[str]
    display_name: Mapped[str]
    role: Mapped[str] = mapped_column(default="customer")


class Account(Base):
    __tablename__ = "accounts"
    id: Mapped[int] = mapped_column(primary_key=True)
    owner_id: Mapped[str] = mapped_column(ForeignKey("users.id"))


class Statement(Base):
    __tablename__ = "statements"
    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    month: Mapped[str]
    balance_cents: Mapped[int]


session = Session(create_engine(os.environ["DATABASE_URL"]))
EOF

cat >app/main.py <<'EOF'
import secrets

import requests
from fastapi import Depends, FastAPI, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy import select, update

from app.auth import current_user
from app.db import Statement, User, session

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

SMS_GATEWAY = "http://sms.partner-gateway.com/v1/send"


class StatementOut(BaseModel):
    id: int
    month: str
    balance_cents: int


class MeOut(BaseModel):
    id: str
    display_name: str


@app.get("/accounts/{account_id}/statements", response_model=list[StatementOut])
def list_statements(
    account_id: int,
    limit: int = 50,
    user: User = Depends(current_user),
):
    return session.scalars(
        select(Statement).where(Statement.account_id == account_id).limit(limit)
    ).all()


@app.patch("/me", response_model=MeOut)
async def update_me(request: Request, user: User = Depends(current_user)):
    session.execute(
        update(User).where(User.id == user.id).values(**(await request.json()))
    )
    session.commit()
    return session.get(User, user.id)


@app.post("/me/phone/verify", status_code=202)
def send_phone_code(user: User = Depends(current_user)):
    code = f"{secrets.randbelow(10**6):06d}"
    requests.post(SMS_GATEWAY, json={"to": user.phone, "text": f"Code: {code}"})
    return {}


@app.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: str, user: User = Depends(current_user)):
    target = session.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404)
    session.delete(target)
    session.commit()
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
