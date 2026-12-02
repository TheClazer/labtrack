from datetime import date, datetime, timezone
from decimal import Decimal

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from gridfs.errors import NoFile
from sqlalchemy import text
from sqlalchemy.orm import Session

from .. import mongo, nlp
from ..db import call_proc, one, rows
from ..models import FAILURE_TYPES, OUTCOMES, SEVERITIES, Repair, RepairPart
from ..security import LAB_USERS, MANAGERS, Ctx, ctx, require  # noqa: F401

router = APIRouter(prefix="/api", tags=["failures"])

OPEN = ("reported", "assigned", "in_progress")
MAX_PHOTO_BYTES = 5 * 1024 * 1024


# ------------------------------------------------------------- search
@router.get("/failures")
def search_failures(
    c: Ctx = Depends(ctx),
    q: str | None = None,
    lab_id: int | None = None,
    category: str | None = None,
    model: str | None = None,
    failure_type: str | None = None,
    severity: str | None = None,
    status: str | None = Query(None, pattern="^(open|reported|assigned|in_progress|resolved|closed)$"),
    technician_id: int | None = None,
    vendor_id: int | None = None,
    equipment_id: int | None = None,
    mine: bool = False,
    date_from: date | None = None,
    date_to: date | None = None,
    page: int = Query(1, ge=1),
    size: int = Query(25, ge=1, le=200),
):
    where, p = ["1=1"], {}
    if q:
        where.append("(description LIKE :q OR equipment_name LIKE :q OR serial_number LIKE :q OR CAST(failure_id AS CHAR) = :qid)")
        p["q"], p["qid"] = f"%{q}%", q.strip().lstrip("#")
    if lab_id:
        where.append("lab_id = :lab_id"); p["lab_id"] = lab_id
    if category:
        where.append("category = :category"); p["category"] = category
    if model:
        where.append("model_number = :model"); p["model"] = model
    if failure_type:
        where.append("failure_type = :ft"); p["ft"] = failure_type
    if severity:
        where.append("severity = :sev"); p["sev"] = severity
    if status == "open":
        where.append("report_status IN ('reported','assigned','in_progress')")
    elif status:
        where.append("report_status = :st"); p["st"] = status
    if technician_id:
        where.append("EXISTS (SELECT 1 FROM Repairs r WHERE r.failure_id = d.failure_id AND r.technician_id = :tech)")
        p["tech"] = technician_id
    if vendor_id:
        where.append("""EXISTS (SELECT 1 FROM Repairs r JOIN Technicians t ON t.technician_id = r.technician_id
                                WHERE r.failure_id = d.failure_id AND t.vendor_id = :vendor)""")
        p["vendor"] = vendor_id
    if equipment_id:
        where.append("equipment_id = :eq"); p["eq"] = equipment_id
    if mine:
        if c.is_("technician"):
            where.append("""EXISTS (SELECT 1 FROM Repairs r JOIN Technicians t ON t.technician_id = r.technician_id
                                    WHERE r.failure_id = d.failure_id AND t.user_id = :me)""")
        elif c.is_("incharge"):
            where.append("incharge_id = :me")
        else:
            where.append("reported_by = :me")
        p["me"] = c.uid
    if date_from:
        where.append("reported_date >= :df"); p["df"] = date_from
    if date_to:
        where.append("reported_date <= :dt"); p["dt"] = date_to
    cond = " AND ".join(where)
    total = one(c.db, f"SELECT COUNT(*) AS n FROM v_failure_details d WHERE {cond}", p)["n"]
    p.update(limit=size, offset=(page - 1) * size)
    items = rows(c.db, f"""SELECT * FROM v_failure_details d WHERE {cond}
                           ORDER BY FIELD(report_status,'reported','assigned','in_progress','resolved','closed'),
                                    reported_date DESC, failure_id DESC
                           LIMIT :limit OFFSET :offset""", p)
    return {"total": total, "page": page, "size": size, "items": items}


@router.get("/failures/{failure_id}")
def failure_detail(failure_id: int, c: Ctx = Depends(ctx)):
    f = _failure(c.db, failure_id)
    repairs = rows(c.db, "SELECT * FROM v_repair_details WHERE failure_id = :f ORDER BY start_date, repair_id", {"f": failure_id})
    for r in repairs:
        r["parts"] = rows(c.db, """SELECT sp.part_id, sp.part_name, sp.part_number, sp.unit_cost, rp.quantity_used,
                                          rp.quantity_used * sp.unit_cost AS line_cost
                                     FROM Repair_Parts rp JOIN Spare_Parts sp ON sp.part_id = rp.part_id
                                    WHERE rp.repair_id = :r""", {"r": r["repair_id"]})
    audit = rows(c.db, """SELECT a.audit_id, a.action, a.old_value, a.new_value, a.performed_at, a.remarks,
                                 u.name AS performed_by_name, u.role AS performed_by_role
                            FROM Failure_Audit a LEFT JOIN Users u ON u.user_id = a.performed_by
                           WHERE a.failure_id = :f ORDER BY a.performed_at, a.audit_id""", {"f": failure_id})

    docs = {"available": mongo.available(), "nlp": None, "notes": [], "diagnostics": [], "photos": []}
    if docs["available"]:
        m = mongo.mdb()
        docs["nlp"] = _clean_doc(m.failure_nlp.find_one({"failure_id": failure_id}))
        if not c.is_(*LAB_USERS):
            docs["notes"] = [_clean_doc(d) for d in m.technician_notes.find({"failure_id": failure_id}).sort("created_at", 1)]
            docs["diagnostics"] = [_clean_doc(d) for d in m.diagnostic_logs.find({"failure_id": failure_id}).sort("logged_at", 1)]
        docs["photos"] = [{"id": str(p._id), "filename": p.filename, "uploaded_at": p.upload_date}
                          for p in mongo.fs().find({"metadata.failure_id": failure_id})]
    if docs["nlp"] is None:
        docs["nlp"] = nlp.analyse(f["description"])
        docs["nlp"]["computed_live"] = True

    return {"failure": f, "repairs": repairs, "audit": audit, "documents": docs,
            "similar": similar_failures(c.db, f, docs["nlp"]),
            "can": _permissions(c, f, repairs)}


def _permissions(c: Ctx, f: dict, repairs: list[dict]) -> dict:
    manages = c.is_("admin") or (c.is_("incharge") and f["incharge_id"] == c.uid)
    active = next((r for r in repairs if r["completion_date"] is None), None)
    tech = one(c.db, "SELECT technician_id FROM Technicians WHERE user_id = :u", {"u": c.uid})
    works_on = bool(active and tech and active["technician_id"] == tech["technician_id"])
    return {
        "assign": manages and f["report_status"] in ("reported", "in_progress") and active is None,
        "close": manages and f["report_status"] in ("reported", "resolved"),
        "start": (works_on or c.is_("admin")) and bool(active) and f["report_status"] == "assigned",
        "complete": (works_on or c.is_("admin")) and bool(active),
        "note": works_on or manages or c.is_("technician"),
        "severity": manages and f["report_status"] in OPEN,
        "see_vendor_contact": c.is_(*MANAGERS),
    }


# ------------------------------------------------------------- report
@router.post("/failures", status_code=201)
async def report_failure(
    c: Ctx = Depends(ctx),
    equipment_id: int = Form(...),
    description: str = Form(..., min_length=10, max_length=4000),
    severity: str = Form("medium"),
    failure_type: str = Form("auto"),
    photos: list[UploadFile] = File(default=[]),
):
    if severity not in SEVERITIES:
        raise HTTPException(422, "Unknown severity")
    analysis = nlp.analyse(description)
    ftype = analysis["fault_category"] if failure_type == "auto" else failure_type
    if ftype not in FAILURE_TYPES:
        raise HTTPException(422, "Unknown failure type")

    blobs = []
    for up in photos[:4]:
        if not (up.content_type or "").startswith("image/"):
            raise HTTPException(422, f"{up.filename} is not an image")
        data = await up.read()
        if len(data) > MAX_PHOTO_BYTES:
            raise HTTPException(413, f"{up.filename} is larger than 5 MB")
        blobs.append((up.filename, up.content_type, data))

    failure_id = call_proc(c.db, "sp_report_failure",
                           [equipment_id, c.uid, ftype, description.strip(), severity], out="fid")

    stored_photos = 0
    if mongo.available():
        mongo.mdb().failure_nlp.update_one(
            {"failure_id": failure_id},
            {"$set": {**analysis, "failure_id": failure_id, "equipment_id": equipment_id,
                      "source": "report_description", "type_chosen_by": "nlp" if failure_type == "auto" else "user"}},
            upsert=True)
        grid = mongo.fs()
        for name, ctype, data in blobs:
            grid.put(data, filename=name, content_type=ctype,
                     metadata={"failure_id": failure_id, "equipment_id": equipment_id, "uploaded_by": c.uid})
            stored_photos += 1

    f = _failure(c.db, failure_id)
    return {"failure_id": failure_id, "failure_type": ftype, "nlp": _jsonable(analysis),
            "photos_stored": stored_photos, "similar": similar_failures(c.db, f, analysis)}


class AnalyseIn(BaseModel):
    text: str = Field(min_length=3, max_length=4000)
    equipment_id: int | None = None


@router.post("/nlp/analyse")
def analyse_text(body: AnalyseIn, c: Ctx = Depends(ctx)):
    """Live preview while a user types a failure description."""
    result = _jsonable(nlp.analyse(body.text))
    if body.equipment_id:
        fake = {"failure_id": 0, "equipment_id": body.equipment_id, "reported_date": date.today()}
        eq = one(c.db, "SELECT model_number FROM Equipment WHERE equipment_id = :e", {"e": body.equipment_id})
        if eq:
            fake["model_number"] = eq["model_number"]
            result["similar"] = similar_failures(c.db, fake, result)
    return result


# ------------------------------------------------------------- workflow
class AssignIn(BaseModel):
    technician_id: int


@router.post("/failures/{failure_id}/assign")
def assign(failure_id: int, body: AssignIn, c: Ctx = Depends(require("incharge", "admin"))):
    f = _failure(c.db, failure_id)
    _must_manage(c, f)
    repair_id = call_proc(c.db, "sp_assign_failure", [failure_id, body.technician_id, c.uid], out="rid")
    return {"repair_id": repair_id}


@router.post("/repairs/{repair_id}/start")
def start_repair(repair_id: int, c: Ctx = Depends(require("technician", "admin"))):
    _must_work_on(c, repair_id)
    call_proc(c.db, "sp_start_repair", [repair_id, c.uid])
    return {"ok": True}


class PartLine(BaseModel):
    part_id: int
    quantity_used: int = Field(ge=1, le=500)


class CompleteIn(BaseModel):
    repair_outcome: str
    action_taken: str = Field(min_length=5, max_length=4000)
    repair_cost: Decimal = Field(ge=0, le=10_000_000)
    completion_date: date | None = None
    parts: list[PartLine] = []


@router.post("/repairs/{repair_id}/complete")
def complete_repair(repair_id: int, body: CompleteIn, c: Ctx = Depends(require("technician", "admin"))):
    if body.repair_outcome not in OUTCOMES or body.repair_outcome == "pending":
        raise HTTPException(422, "Choose a final outcome")
    repair = _must_work_on(c, repair_id)
    if repair.completion_date is not None:
        raise HTTPException(409, "This repair is already completed")
    if body.completion_date and not (repair.start_date <= body.completion_date <= date.today()):
        raise HTTPException(422, "Completion date must be between the start date and today")
    # Part lines are flushed first; sp_complete_repair's START TRANSACTION commits
    # them together with the completion (preconditions were checked above).
    merged: dict[int, int] = {}
    for line in body.parts:
        merged[line.part_id] = merged.get(line.part_id, 0) + line.quantity_used
    for part_id, qty in merged.items():
        existing = c.db.get(RepairPart, (repair_id, part_id))
        if existing:
            existing.quantity_used += qty
        else:
            c.db.add(RepairPart(repair_id=repair_id, part_id=part_id, quantity_used=qty))
    c.db.flush()
    call_proc(c.db, "sp_complete_repair",
              [repair_id, body.repair_outcome, body.action_taken.strip(), body.repair_cost,
               body.completion_date, c.uid])
    if mongo.available():
        mongo.mdb().technician_notes.insert_one(_note_doc(c, repair.failure_id, repair_id, body.action_taken, kind="completion"))
    return {"ok": True}


class CloseIn(BaseModel):
    remarks: str | None = Field(None, max_length=255)


@router.post("/failures/{failure_id}/close")
def close(failure_id: int, body: CloseIn, c: Ctx = Depends(require("incharge", "admin"))):
    f = _failure(c.db, failure_id)
    _must_manage(c, f)
    call_proc(c.db, "sp_close_failure", [failure_id, c.uid, body.remarks or "Verified and closed"])
    return {"ok": True}


class SeverityIn(BaseModel):
    severity: str


@router.patch("/failures/{failure_id}/severity")
def change_severity(failure_id: int, body: SeverityIn, c: Ctx = Depends(require("incharge", "admin"))):
    if body.severity not in SEVERITIES:
        raise HTTPException(422, "Unknown severity")
    f = _failure(c.db, failure_id)
    _must_manage(c, f)
    c.db.execute(text("UPDATE Failure_Reports SET severity = :s WHERE failure_id = :f"),
                 {"s": body.severity, "f": failure_id})
    c.db.commit()   # audited by trg_fr_after_update
    return {"ok": True}


# ------------------------------------------------------------- documents (MongoDB)
class NoteIn(BaseModel):
    text: str = Field(min_length=3, max_length=4000)


@router.post("/failures/{failure_id}/notes", status_code=201)
def add_note(failure_id: int, body: NoteIn, c: Ctx = Depends(require("technician", "incharge", "admin"))):
    f = _failure(c.db, failure_id)
    m = mongo.require_mongo()
    rep = one(c.db, "SELECT repair_id FROM v_latest_repair WHERE failure_id = :f", {"f": failure_id})
    doc = _note_doc(c, failure_id, rep["repair_id"] if rep else None, body.text, equipment_id=f["equipment_id"])
    m.technician_notes.insert_one(doc)
    return _clean_doc(doc)


class DiagnosticIn(BaseModel):
    source: str = Field(min_length=2, max_length=60)       # e.g. "multimeter", "POST beep code", "syslog"
    summary: str = Field(min_length=2, max_length=500)
    readings: dict = {}                                     # schemaless key/value measurements
    log_text: str | None = Field(None, max_length=20000)


@router.post("/failures/{failure_id}/diagnostics", status_code=201)
def add_diagnostic(failure_id: int, body: DiagnosticIn, c: Ctx = Depends(require("technician", "incharge", "admin"))):
    f = _failure(c.db, failure_id)
    m = mongo.require_mongo()
    doc = {"failure_id": failure_id, "equipment_id": f["equipment_id"], "source": body.source,
           "summary": body.summary, "readings": body.readings, "log_text": body.log_text,
           "logged_by": c.uid, "logged_by_name": c.user.name, "logged_at": datetime.now(timezone.utc)}
    m.diagnostic_logs.insert_one(doc)
    return _clean_doc(doc)


@router.post("/failures/{failure_id}/photos", status_code=201)
async def add_photo(failure_id: int, photo: UploadFile = File(...), c: Ctx = Depends(ctx)):
    f = _failure(c.db, failure_id)
    if not (photo.content_type or "").startswith("image/"):
        raise HTTPException(422, "Only images can be attached")
    data = await photo.read()
    if len(data) > MAX_PHOTO_BYTES:
        raise HTTPException(413, "Image is larger than 5 MB")
    pid = mongo.fs().put(data, filename=photo.filename, content_type=photo.content_type,
                         metadata={"failure_id": failure_id, "equipment_id": f["equipment_id"], "uploaded_by": c.uid})
    return {"id": str(pid)}


@router.get("/photos/{photo_id}")
def get_photo(photo_id: str, c: Ctx = Depends(ctx)):
    try:
        grid_out = mongo.fs().get(ObjectId(photo_id))
    except (InvalidId, NoFile):
        raise HTTPException(404, "Photo not found")
    return StreamingResponse(grid_out, media_type=getattr(grid_out, "content_type", None) or "image/jpeg")


# ------------------------------------------------------------- helpers
def similar_failures(db: Session, f: dict, analysis: dict) -> list[dict]:
    """Repeated / similar failures on the same equipment (any time) or the same
    model (last 365 days), ranked by NLP tag similarity."""
    candidates = rows(db, """
        SELECT f.failure_id, f.equipment_id, f.reported_date, f.failure_type, f.report_status, f.description,
               e.equipment_name, e.model_number, l.lab_name,
               (f.equipment_id = :eq) AS same_equipment
          FROM Failure_Reports f
          JOIN Equipment e    ON e.equipment_id = f.equipment_id
          JOIN Laboratories l ON l.lab_id = e.lab_id
         WHERE f.failure_id <> :fid
           AND (f.equipment_id = :eq
                OR (e.model_number = :model AND f.reported_date >= CURDATE() - INTERVAL 365 DAY))
         ORDER BY f.reported_date DESC LIMIT 200""",
        {"eq": f["equipment_id"], "fid": f.get("failure_id", 0), "model": f.get("model_number", "")})
    if not candidates:
        return []
    stored = {}
    if mongo.available():
        ids = [c["failure_id"] for c in candidates]
        stored = {d["failure_id"]: d for d in mongo.mdb().failure_nlp.find({"failure_id": {"$in": ids}},
                                                                             {"_id": 0, "failure_id": 1, "components": 1,
                                                                              "symptoms": 1, "fault_category": 1})}
    out = []
    for cand in candidates:
        other = stored.get(cand["failure_id"]) or nlp.analyse(cand["description"])
        score = nlp.similarity(analysis, other)
        if cand["same_equipment"]:
            score = min(1.0, score + 0.15)
        if score >= 0.4:
            shared = sorted((set(analysis.get("components", [])) & set(other.get("components", [])))
                            | (set(analysis.get("symptoms", [])) & set(other.get("symptoms", []))))
            out.append({k: cand[k] for k in ("failure_id", "equipment_id", "reported_date", "failure_type",
                                              "report_status", "equipment_name", "lab_name")}
                       | {"same_equipment": bool(cand["same_equipment"]), "score": round(score, 2), "shared": shared})
    out.sort(key=lambda d: (-d["score"], -d["same_equipment"]))
    return out[:8]


def _failure(db: Session, failure_id: int) -> dict:
    f = one(db, "SELECT * FROM v_failure_details WHERE failure_id = :f", {"f": failure_id})
    if f is None:
        raise HTTPException(404, "Failure report not found")
    return f


def _must_manage(c: Ctx, f: dict) -> None:
    if c.is_("incharge") and f["incharge_id"] != c.uid:
        raise HTTPException(403, "Only the incharge of this laboratory can do this")


def _must_work_on(c: Ctx, repair_id: int) -> Repair:
    repair = c.db.get(Repair, repair_id)
    if repair is None:
        raise HTTPException(404, "Repair not found")
    if c.is_("technician"):
        tech = one(c.db, "SELECT technician_id FROM Technicians WHERE user_id = :u", {"u": c.uid})
        if not tech or tech["technician_id"] != repair.technician_id:
            raise HTTPException(403, "This repair is assigned to another technician")
    return repair


def _note_doc(c: Ctx, failure_id: int, repair_id: int | None, text: str, kind: str = "note",
              equipment_id: int | None = None) -> dict:
    if equipment_id is None:
        equipment_id = one(c.db, "SELECT equipment_id FROM Failure_Reports WHERE failure_id = :f",
                           {"f": failure_id})["equipment_id"]
    return {"failure_id": failure_id, "repair_id": repair_id, "equipment_id": equipment_id, "kind": kind,
            "author_id": c.uid, "author_name": c.user.name, "author_role": c.role,
            "text": text.strip(), "nlp": nlp.analyse(text), "created_at": datetime.now(timezone.utc)}


def _jsonable(d: dict) -> dict:
    return {k: (v.isoformat() if isinstance(v, datetime) else v) for k, v in d.items()}


def _clean_doc(d: dict | None) -> dict | None:
    if d is None:
        return None
    d = dict(d)
    if "_id" in d:
        d["id"] = str(d.pop("_id"))
    return d
