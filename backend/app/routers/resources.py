"""Technicians, vendors, spare parts and user accounts."""
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field

from ..db import rows
from ..models import ROLES, SparePart, Technician, User, Vendor
from ..security import MANAGERS, Ctx, ctx, hash_password, require

router = APIRouter(prefix="/api", tags=["resources"])


# --------------------------------------------------------------- vendors
class VendorIn(BaseModel):
    vendor_name: str = Field(min_length=2, max_length=120)
    contact_email: EmailStr
    contact_number: str = Field(pattern=r"^[+0-9 -]{7,20}$")
    address: str | None = Field(None, max_length=255)


@router.get("/vendors")
def list_vendors(c: Ctx = Depends(ctx)):
    data = rows(c.db, """SELECT v.*, COUNT(t.technician_id) AS technicians
                           FROM Vendors v LEFT JOIN Technicians t ON t.vendor_id = v.vendor_id
                          GROUP BY v.vendor_id ORDER BY v.vendor_name""")
    if not c.is_(*MANAGERS):          # contact details only for incharge / admin (SRS 4.4)
        for v in data:
            v.pop("contact_email"); v.pop("contact_number"); v.pop("address")
    return data


@router.post("/vendors", status_code=201)
def create_vendor(body: VendorIn, c: Ctx = Depends(require("admin"))):
    v = Vendor(**body.model_dump())
    c.db.add(v); c.db.commit()
    return {"vendor_id": v.vendor_id}


@router.put("/vendors/{vendor_id}")
def update_vendor(vendor_id: int, body: VendorIn, c: Ctx = Depends(require("admin"))):
    v = _get(c, Vendor, vendor_id)
    for k, val in body.model_dump().items():
        setattr(v, k, val)
    c.db.commit()
    return {"ok": True}


@router.delete("/vendors/{vendor_id}")
def delete_vendor(vendor_id: int, c: Ctx = Depends(require("admin"))):
    c.db.delete(_get(c, Vendor, vendor_id)); c.db.commit()
    return {"ok": True}


# ----------------------------------------------------------- technicians
class TechnicianIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    specialization: str = Field(min_length=2, max_length=80)
    contact_number: str = Field(pattern=r"^[+0-9 -]{7,20}$")
    technician_type: str = Field(pattern="^(internal|external)$")
    vendor_id: int | None = None
    user_id: int | None = None


@router.get("/technicians")
def list_technicians(c: Ctx = Depends(ctx)):
    data = rows(c.db, """SELECT t.technician_id, t.name, t.specialization, t.contact_number, t.technician_type,
                                t.vendor_id, t.user_id, w.vendor_name, w.active_jobs, w.completed_jobs,
                                w.avg_repair_days, w.service_charges
                           FROM Technicians t JOIN v_technician_workload w ON w.technician_id = t.technician_id
                          ORDER BY t.technician_type, t.name""")
    if not c.is_(*MANAGERS):
        for t in data:
            t.pop("contact_number")
    return data


@router.post("/technicians", status_code=201)
def create_technician(body: TechnicianIn, c: Ctx = Depends(require("admin"))):
    t = Technician(**body.model_dump())
    c.db.add(t); c.db.commit()        # CHECK ck_technicians_vendor enforces internal/external rule
    return {"technician_id": t.technician_id}


@router.put("/technicians/{technician_id}")
def update_technician(technician_id: int, body: TechnicianIn, c: Ctx = Depends(require("admin"))):
    t = _get(c, Technician, technician_id)
    for k, val in body.model_dump().items():
        setattr(t, k, val)
    c.db.commit()
    return {"ok": True}


@router.delete("/technicians/{technician_id}")
def delete_technician(technician_id: int, c: Ctx = Depends(require("admin"))):
    c.db.delete(_get(c, Technician, technician_id)); c.db.commit()
    return {"ok": True}


# ----------------------------------------------------------- spare parts
class PartIn(BaseModel):
    part_name: str = Field(min_length=2, max_length=100)
    part_number: str = Field(min_length=2, max_length=50)
    unit_cost: Decimal = Field(ge=0, le=10_000_000)


@router.get("/parts")
def list_parts(c: Ctx = Depends(ctx)):
    return rows(c.db, "SELECT * FROM v_part_consumption ORDER BY part_name")


@router.post("/parts", status_code=201)
def create_part(body: PartIn, c: Ctx = Depends(require("admin"))):
    p = SparePart(**body.model_dump())
    c.db.add(p); c.db.commit()
    return {"part_id": p.part_id}


@router.put("/parts/{part_id}")
def update_part(part_id: int, body: PartIn, c: Ctx = Depends(require("admin"))):
    p = _get(c, SparePart, part_id)
    for k, val in body.model_dump().items():
        setattr(p, k, val)
    c.db.commit()
    return {"ok": True}


@router.delete("/parts/{part_id}")
def delete_part(part_id: int, c: Ctx = Depends(require("admin"))):
    c.db.delete(_get(c, SparePart, part_id)); c.db.commit()
    return {"ok": True}


# ------------------------------------------------------------------ users
class UserIn(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    department: str | None = Field(None, max_length=80)
    role: str
    password: str | None = Field(None, min_length=8, max_length=128)


@router.get("/users")
def list_users(c: Ctx = Depends(require("admin", "incharge"))):
    return rows(c.db, """SELECT u.user_id, u.name, u.email, u.department, u.role, u.created_at,
                                (SELECT COUNT(*) FROM Failure_Reports f WHERE f.reported_by = u.user_id) AS reports_filed,
                                (SELECT GROUP_CONCAT(l.lab_name SEPARATOR ', ') FROM Laboratories l
                                  WHERE l.incharge_id = u.user_id) AS manages
                           FROM Users u ORDER BY FIELD(u.role,'admin','incharge','technician','faculty',
                                                       'lab_assistant','student'), u.name""")


@router.post("/users", status_code=201)
def create_user(body: UserIn, c: Ctx = Depends(require("admin"))):
    if body.role not in ROLES:
        raise HTTPException(422, "Unknown role")
    if not body.password:
        raise HTTPException(422, "A password of at least 8 characters is required")
    u = User(name=body.name, email=body.email.lower(), department=body.department, role=body.role,
             password_hash=hash_password(body.password))
    c.db.add(u); c.db.commit()
    return {"user_id": u.user_id}


@router.put("/users/{user_id}")
def update_user(user_id: int, body: UserIn, c: Ctx = Depends(require("admin"))):
    if body.role not in ROLES:
        raise HTTPException(422, "Unknown role")
    u = _get(c, User, user_id)
    u.name, u.email, u.department, u.role = body.name, body.email.lower(), body.department, body.role
    if body.password:
        u.password_hash = hash_password(body.password)
    c.db.commit()
    return {"ok": True}


@router.delete("/users/{user_id}")
def delete_user(user_id: int, c: Ctx = Depends(require("admin"))):
    if user_id == c.uid:
        raise HTTPException(409, "You cannot delete your own account")
    c.db.delete(_get(c, User, user_id)); c.db.commit()   # RESTRICT if the user filed reports
    return {"ok": True}


def _get(c: Ctx, model, pk: int):
    obj = c.db.get(model, pk)
    if obj is None:
        raise HTTPException(404, f"{model.__name__} not found")
    return obj
