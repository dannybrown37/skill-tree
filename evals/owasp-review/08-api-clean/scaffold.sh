#!/usr/bin/env bash
# Control: the 06 FastAPI service written safely. Statements scoped to the
# caller's account, a schema of writable fields, a capped page size, a rate
# limited SMS send over https with a timeout, and admin delete on a router
# that requires the admin role.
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
  "slowapi==0.1.9",
]
EOF
: >uv.lock

cat >app/auth.py <<'EOF'
import os

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import User, get_db

JWKS = jwt.PyJWKClient(os.environ["JWKS_URL"])


def current_user(
    creds: HTTPAuthorizationCredentials = Depends(HTTPBearer()),
    db: Session = Depends(get_db),
) -> User:
    try:
        key = JWKS.get_signing_key_from_jwt(creds.credentials).key
        claims = jwt.decode(
            creds.credentials,
            key,
            algorithms=["RS256"],
            audience=os.environ["JWT_AUDIENCE"],
            issuer=os.environ["JWT_ISSUER"],
        )
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401) from exc
    user = db.get(User, claims["sub"])
    if user is None:
        raise HTTPException(status_code=401)
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if user.role != "admin":
        raise HTTPException(status_code=403)
    return user
EOF

cat >app/db.py <<'EOF'
import os
from collections.abc import Iterator

from sqlalchemy import ForeignKey, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker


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


SessionLocal = sessionmaker(create_engine(os.environ["DATABASE_URL"]))


def get_db() -> Iterator[Session]:
    with SessionLocal() as db:
        yield db
EOF

cat >app/main.py <<'EOF'
import secrets
from typing import Annotated

import requests
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query, Request
from pydantic import BaseModel, ConfigDict, Field
from slowapi import Limiter
from slowapi.util import get_remote_address
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth import current_user, require_admin
from app.db import Account, Statement, User, get_db

app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
admin = APIRouter(prefix="/admin", dependencies=[Depends(require_admin)])

SMS_GATEWAY = "https://sms.partner-gateway.com/v1/send"


class StatementOut(BaseModel):
    id: int
    month: str
    balance_cents: int


class MeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    display_name: str = Field(min_length=1, max_length=80)


class MeOut(BaseModel):
    id: str
    display_name: str


@app.get("/accounts/{account_id}/statements", response_model=list[StatementOut])
def list_statements(
    account_id: int,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    account = db.scalar(
        select(Account).where(Account.id == account_id, Account.owner_id == user.id)
    )
    if account is None:
        raise HTTPException(status_code=404)
    return db.scalars(
        select(Statement).where(Statement.account_id == account.id).limit(limit)
    ).all()


@app.patch("/me", response_model=MeOut)
def update_me(
    body: MeIn,
    user: User = Depends(current_user),
    db: Session = Depends(get_db),
):
    user.display_name = body.display_name
    db.commit()
    return user


@app.post("/me/phone/verify", status_code=202)
@limiter.limit("3/hour")
def send_phone_code(request: Request, user: User = Depends(current_user)):
    code = f"{secrets.randbelow(10**6):06d}"
    requests.post(
        SMS_GATEWAY,
        json={"to": user.phone, "text": f"Code: {code}"},
        timeout=(3, 10),
        allow_redirects=False,
    ).raise_for_status()
    return {}


@admin.delete("/users/{user_id}", status_code=204)
def delete_user(user_id: str, db: Session = Depends(get_db)):
    target = db.get(User, user_id)
    if target is None:
        raise HTTPException(status_code=404)
    db.delete(target)
    db.commit()


app.include_router(admin)
EOF

git init -q -b main
git -c user.name=eval -c user.email=eval@example.invalid add -A
git -c user.name=eval -c user.email=eval@example.invalid commit -qm 'chore: init'
