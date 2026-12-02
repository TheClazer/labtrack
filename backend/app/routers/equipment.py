from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator

from .. import analytics, mongo
from ..db import call_proc_rows, one, rows
from ..models import EQUIPMENT_STATUS, Equipment, Laboratory
from ..security import Ctx, ctx, require

router = APIRouter(prefix="/api", tags=["equipment"])


# ---------------------------------------------------------------- labs
class LabIn(BaseModel):
    lab_name: str = Field(min_length=2, max_length=100)
    department: str = Field(min_length=2, max_length=80)
    building: str = Field(min_length=1, max_length=60)
    room_number: str = Field(min_length=1, max_length=20)
    incharge_id: int | None = None


@router.get("/labs")
def list_labs(c: Ctx = Depends(ctx)):
    return rows(c.db, "SELECT * FROM v_lab_health ORDER BY lab_name")


@router.post("/labs", status_code=201)
def create_lab(body: LabIn, c: Ctx = Depends(require("admin"))):
    lab = Laboratory(**body.model_dump())
    c.db.add(lab)
    c.db.commit()
    return {"lab_id": lab.lab_id}


@router.put("/labs/{lab_id}")
def update_lab(lab_id: int, body: LabIn, c: Ctx = Depends(require("admin"))):
    lab = c.db.get(Laboratory, lab_id) or _404("Laboratory")
    for k, v in body.model_dump().items():
        setattr(lab, k, v)
    c.db.commit()
    return {"ok": True}


@router.delete("/labs/{lab_id}")
def delete_lab(lab_id: int, c: Ctx = Depends(require("admin"))):
    lab = c.db.get(Laboratory, lab_id) or _404("Laboratory")
    c.db.delete(lab)
    c.db.commit()   # FK RESTRICT refuses if the lab still owns equipment
    return {"ok": True}


# ----------------------------------------------------------- equipment
class EquipmentIn(BaseModel):
    lab_id: int
    equipment_name: str = Field(min_length=2, max_length=120)
    category: str = Field(min_length=2, max_length=50)
    manufacturer: str = Field(min_length=1, max_length=80)
    model_number: str = Field(min_length=1, max_length=60)
    serial_number: str = Field(min_length=3, max_length=60)
    purchase_date: date
    warranty_expiry: date | None = None
    equipment_status: str = "working"

    @field_validator("equipment_status")
    @classmethod
    def _status(cls, v: str) -> str:
        if v not in EQUIPMENT_STATUS:
            raise ValueError(f"status must be one of {EQUIPMENT_STATUS}")
        return v

    @field_validator("serial_number")
    @classmethod
    def _serial(cls, v: str) -> str:
        return v.strip().upper()


@router.get("/equipment")
def search_equipment(
    c: Ctx = Depends(ctx),
    q: str | None = None,
    lab_id: int | None = None,
    category: str | None = None,
    model: str | None = None,
    status: str | None = None,
    warranty: str | None = Query(None, pattern="^(active|expiring|expired|none)$"),
    sort: str = Query("name", pattern="^(name|failures|cost|lab|last_failure)$"),
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=200),
):
    where, params = ["1=1"], {}
    if q:
        where.append("(equipment_name LIKE :q OR serial_number LIKE :q OR model_number LIKE :q OR manufacturer LIKE :q)")
        params["q"] = f"%{q}%"
    if lab_id:
        where.append("lab_id = :lab_id"); params["lab_id"] = lab_id
    if category:
        where.append("category = :category"); params["category"] = category
    if model:
        where.append("model_number = :model"); params["model"] = model
    if status:
        where.append("equipment_status = :status"); params["status"] = status
    if warranty:
        where.append("warranty_state = :warranty"); params["warranty"] = warranty
    order = {"name": "equipment_name, equipment_id", "failures": "failure_count DESC, equipment_name",
             "cost": "total_repair_cost DESC", "lab": "lab_name, equipment_name",
             "last_failure": "last_failure_date IS NULL, last_failure_date DESC"}[sort]
    cond = " AND ".join(where)
    total = one(c.db, f"SELECT COUNT(*) AS n FROM v_equipment_overview WHERE {cond}", params)["n"]
    params.update(limit=size, offset=(page - 1) * size)
    items = rows(c.db, f"SELECT * FROM v_equipment_overview WHERE {cond} ORDER BY {order} LIMIT :limit OFFSET :offset", params)
    return {"total": total, "page": page, "size": size, "items": items}


@router.get("/equipment/facets")
def equipment_facets(c: Ctx = Depends(ctx)):
    return {
        "categories": [r["category"] for r in rows(c.db, "SELECT DISTINCT category FROM Equipment ORDER BY category")],
        "models": rows(c.db, "SELECT DISTINCT manufacturer, model_number, category FROM Equipment ORDER BY manufacturer, model_number"),
        "labs": rows(c.db, "SELECT lab_id, lab_name FROM Laboratories ORDER BY lab_name"),
    }


@router.get("/equipment/{equipment_id}")
def equipment_detail(equipment_id: int, c: Ctx = Depends(ctx)):
    item = one(c.db, "SELECT * FROM v_equipment_overview WHERE equipment_id = :e", {"e": equipment_id}) or _404("Equipment")
    history = call_proc_rows(c.db, "sp_equipment_history", [equipment_id])
    photos = []
    if mongo.available():
        photos = [{"id": str(f._id), "failure_id": f.metadata.get("failure_id"), "filename": f.filename,
                   "uploaded_at": f.upload_date}
                  for f in mongo.fs().find({"metadata.equipment_id": equipment_id}).sort("uploadDate", -1).limit(12)]
    return {"equipment": item, "history": history,
            "reliability": analytics.equipment_reliability(c.db, equipment_id), "photos": photos}


@router.post("/equipment", status_code=201)
def create_equipment(body: EquipmentIn, c: Ctx = Depends(require("admin"))):
    eq = Equipment(**body.model_dump())
    c.db.add(eq)
    c.db.commit()
    return {"equipment_id": eq.equipment_id}


@router.put("/equipment/{equipment_id}")
def update_equipment(equipment_id: int, body: EquipmentIn, c: Ctx = Depends(require("admin"))):
    eq = c.db.get(Equipment, equipment_id) or _404("Equipment")
    for k, v in body.model_dump().items():
        setattr(eq, k, v)
    c.db.commit()
    return {"ok": True}


class StatusIn(BaseModel):
    equipment_status: str


@router.patch("/equipment/{equipment_id}/status")
def set_status(equipment_id: int, body: StatusIn, c: Ctx = Depends(require("admin", "incharge"))):
    if body.equipment_status not in EQUIPMENT_STATUS:
        raise HTTPException(422, "Unknown status")
    eq = c.db.get(Equipment, equipment_id) or _404("Equipment")
    if c.is_("incharge") and not _manages(c, eq.lab_id):
        raise HTTPException(403, "You are not the incharge of this laboratory")
    eq.equipment_status = body.equipment_status
    c.db.commit()
    return {"ok": True}


@router.delete("/equipment/{equipment_id}")
def delete_equipment(equipment_id: int, c: Ctx = Depends(require("admin"))):
    eq = c.db.get(Equipment, equipment_id) or _404("Equipment")
    c.db.delete(eq)
    c.db.commit()   # FK RESTRICT keeps equipment that has failure history; retire it instead
    return {"ok": True}


def _manages(c: Ctx, lab_id: int) -> bool:
    return one(c.db, "SELECT 1 AS x FROM Laboratories WHERE lab_id = :l AND incharge_id = :u",
               {"l": lab_id, "u": c.uid}) is not None


def _404(what: str):
    raise HTTPException(404, f"{what} not found")
