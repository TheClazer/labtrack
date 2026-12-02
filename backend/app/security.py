"""Passwords (bcrypt), JWT tokens and role-based access dependencies."""
from datetime import datetime, timedelta, timezone
from typing import Iterator

import bcrypt
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from . import config
from .db import act_as, open_session
from .models import User

LAB_USERS = {"student", "faculty", "lab_assistant"}
MANAGERS = {"incharge", "admin"}

_bearer = HTTPBearer(auto_error=False)


def hash_password(raw: str) -> str:
    return bcrypt.hashpw(raw.encode(), bcrypt.gensalt(rounds=10)).decode()


def verify_password(raw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(raw.encode(), hashed.encode())
    except ValueError:
        return False


def create_token(user: User) -> str:
    payload = {
        "sub": str(user.user_id),
        "role": user.role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=config.JWT_HOURS),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm="HS256")


def _user_from_token(creds: HTTPAuthorizationCredentials | None, db: Session) -> User:
    if creds is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not signed in")
    try:
        payload = jwt.decode(creds.credentials, config.JWT_SECRET, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Session expired, sign in again")
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Account no longer exists")
    return user


class Ctx:
    """Request context: the signed-in user plus a DB session already tagged with that user."""

    def __init__(self, user: User, db: Session):
        self.user = user
        self.db = db

    @property
    def uid(self) -> int:
        return self.user.user_id

    @property
    def role(self) -> str:
        return self.user.role

    def is_(self, *roles: str) -> bool:
        return self.user.role in roles


def ctx(creds: HTTPAuthorizationCredentials | None = Depends(_bearer)) -> Iterator[Ctx]:
    db, conn = open_session()
    try:
        user = _user_from_token(creds, db)
        act_as(db, user.user_id)
        yield Ctx(user, db)
    finally:
        db.close()
        conn.close()


def require(*roles: str):
    allowed = set(roles)

    def checker(c: Ctx = Depends(ctx)) -> Ctx:
        if c.role not in allowed:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role cannot do this")
        return c

    return checker
