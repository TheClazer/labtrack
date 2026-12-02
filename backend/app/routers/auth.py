from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db, one, rows
from ..models import Laboratory, User
from ..security import Ctx, create_token, ctx, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])


class LoginIn(BaseModel):
    email: str
    password: str


def profile(db: Session, user: User) -> dict:
    tech = one(db, "SELECT technician_id FROM Technicians WHERE user_id = :u", {"u": user.user_id})
    labs = list(db.execute(select(Laboratory.lab_id).where(Laboratory.incharge_id == user.user_id)).scalars())
    return {
        "user_id": user.user_id, "name": user.name, "email": user.email,
        "department": user.department, "role": user.role,
        "technician_id": tech["technician_id"] if tech else None,
        "managed_lab_ids": labs,
    }


@router.post("/login")
def login(body: LoginIn, db: Session = Depends(get_db)):
    user = db.execute(select(User).where(User.email == body.email.strip().lower())).scalar_one_or_none()
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(401, "Wrong email or password")
    return {"token": create_token(user), "user": profile(db, user)}


@router.get("/me")
def me(c: Ctx = Depends(ctx)):
    return profile(c.db, c.user)


@router.get("/demo-accounts")
def demo_accounts(db: Session = Depends(get_db)):
    """One sample account per role, listed on the sign-in screen of the demo build."""
    return rows(db, """
        SELECT u.role, MIN(u.email) AS email
          FROM Users u
          LEFT JOIN Laboratories l ON l.incharge_id = u.user_id
          LEFT JOIN Technicians t  ON t.user_id = u.user_id
         WHERE u.role IN ('student','faculty','lab_assistant','admin')
            OR (u.role = 'incharge' AND l.lab_id IS NOT NULL)
            OR (u.role = 'technician' AND t.technician_id IS NOT NULL)
         GROUP BY u.role
         ORDER BY FIELD(u.role,'admin','incharge','technician','faculty','lab_assistant','student')""")
