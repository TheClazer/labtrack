"""The database itself, made visible: schema, data, routines, integrity rules,
query plans, the trigger-written audit log and the MongoDB side."""
from __future__ import annotations

import re
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from .. import config, mongo
from ..db import rows
from ..security import Ctx, ctx, require

router = APIRouter(prefix="/api/db", tags=["database"])

DB_DIR = config.ROOT_DIR / "database"

# 3NF notes shown beside each relation (functional dependencies on the key only).
NORMAL_FORM = {
    "Users": "user_id â†’ name, email, department, role. email is a candidate key.",
    "Laboratories": "lab_id â†’ lab_name, department, building, room_number, incharge_id. "
                    "lab_name and (building, room_number) are candidate keys.",
    "Equipment": "equipment_id â†’ every attribute. serial_number is a candidate key. Lab details are not "
                 "repeated here: they are reached through lab_id.",
    "Failure_Reports": "failure_id â†’ equipment_id, reported_by, reported_date, failure_type, description, severity, "
                       "report_status. Equipment and reporter details live in their own relations.",
    "Vendors": "vendor_id â†’ vendor_name, contact_email, contact_number, address. vendor_name is a candidate key.",
    "Technicians": "technician_id â†’ name, specialization, contact_number, technician_type, vendor_id. "
                   "Vendor contact data is not copied into technicians.",
    "Repairs": "repair_id â†’ failure_id, technician_id, dates, action_taken, repair_cost, repair_outcome. "
               "downtime_days is derived (completion_date âˆ’ start_date) and not stored.",
    "Spare_Parts": "part_id â†’ part_name, part_number, unit_cost. part_number is a candidate key.",
    "Repair_Parts": "(repair_id, part_id) â†’ quantity_used. Associative relation for the M:N USES relationship.",
    "Failure_Audit": "audit_id â†’ failure_id, action, old_value, new_value, performed_by, performed_at, remarks. "
                     "Written only by triggers.",
}


_CANON = {n.lower(): n for n in NORMAL_FORM}


def canon(name: str) -> str:
    if name.lower() in _CANON:
        return _CANON[name.lower()]
    return _source_objects().get(name.lower(), {}).get("name", name) if name.lower().startswith("v_") else name


def _schema(c: Ctx) -> str:
    return c.db.execute(text("SELECT DATABASE()")).scalar()


@lru_cache(maxsize=1)
def _source_objects() -> dict[str, dict]:
    """Bodies of triggers / procedures / functions / views, read from the SQL files
    (information_schema hides definitions from the least-privilege app account)."""
    import sys
    sys.path.insert(0, str(config.ROOT_DIR / "scripts"))
    from sqlfile import load

    found: dict[str, dict] = {}
    pattern = re.compile(r"CREATE\s+(?:OR\s+REPLACE\s+)?(TRIGGER|PROCEDURE|FUNCTION|VIEW)\s+`?(\w+)`?", re.I)
    for name in ("02_routines.sql", "03_views.sql"):
        for stmt in load(DB_DIR / name):
            m = pattern.search(stmt)
            if not m:
                continue
            lines = stmt.splitlines()
            start = next(i for i, ln in enumerate(lines) if pattern.search(ln))
            comment = [ln.strip("- ").strip() for ln in lines[:start] if ln.strip().startswith("--")]
            found[m.group(2)] = {"kind": m.group(1).lower(), "name": m.group(2),
                                 "comment": " ".join(c for c in comment if c and not set(c) <= {"-"}),
                                 "sql": "\n".join(lines[start:]).strip()}
    return found


@router.get("/schema")
def schema(c: Ctx = Depends(ctx)):
    db = _schema(c)
    tables = rows(c.db, """SELECT table_name AS name, table_type AS type, table_rows AS approx_rows,
                                  ROUND((data_length + index_length) / 1024) AS size_kb, table_comment AS comment
                             FROM information_schema.tables WHERE table_schema = :db
                            ORDER BY table_type, table_name""", {"db": db})
    cols = rows(c.db, """SELECT table_name AS table_name, column_name AS column_name, column_type AS column_type,
                                is_nullable AS is_nullable, column_key AS column_key, column_default AS column_default,
                                extra AS extra, ordinal_position AS ordinal_position
                           FROM information_schema.columns WHERE table_schema = :db
                          ORDER BY table_name, ordinal_position""", {"db": db})
    fks = rows(c.db, """SELECT k.constraint_name AS constraint_name, k.table_name AS table_name, k.column_name AS column_name,
                               k.referenced_table_name AS referenced_table_name,
                               k.referenced_column_name AS referenced_column_name, r.update_rule AS update_rule,
                               r.delete_rule AS delete_rule
                          FROM information_schema.key_column_usage k
                          JOIN information_schema.referential_constraints r
                            ON r.constraint_schema = k.constraint_schema AND r.constraint_name = k.constraint_name
                         WHERE k.table_schema = :db AND k.referenced_table_name IS NOT NULL""", {"db": db})
    checks = rows(c.db, """SELECT t.table_name AS table_name, t.constraint_name AS constraint_name, cc.check_clause AS check_clause
                             FROM information_schema.table_constraints t
                             JOIN information_schema.check_constraints cc
                               ON cc.constraint_schema = t.constraint_schema AND cc.constraint_name = t.constraint_name
                            WHERE t.table_schema = :db AND t.constraint_type = 'CHECK'""", {"db": db})
    uniques = rows(c.db, """SELECT table_name AS table_name, constraint_name AS constraint_name, constraint_type AS constraint_type
                              FROM information_schema.table_constraints
                             WHERE table_schema = :db AND constraint_type IN ('UNIQUE','PRIMARY KEY')""", {"db": db})
    idx = rows(c.db, """SELECT table_name AS table_name, index_name AS index_name, GROUP_CONCAT(column_name ORDER BY seq_in_index) AS columns,
                               MIN(non_unique) AS non_unique, MIN(index_type) AS index_type
                          FROM information_schema.statistics WHERE table_schema = :db
                         GROUP BY table_name, index_name""", {"db": db})

    # Windows MySQL lower-cases table names (lower_case_table_names=1); show the schema's own names.
    for t in tables:
        t["name"] = canon(t["name"])
    for coll in (cols, fks, checks, uniques, idx):
        for r in coll:
            r["table_name"] = canon(r["table_name"])
            if r.get("referenced_table_name"):
                r["referenced_table_name"] = canon(r["referenced_table_name"])

    base = [t for t in tables if t["type"] == "BASE TABLE"]
    for t in base:
        t["rows"] = c.db.execute(text(f"SELECT COUNT(*) FROM `{t['name']}`")).scalar()

    by_table: dict[str, dict] = {t["name"]: {**t, "columns": [], "foreign_keys": [], "checks": [], "indexes": [],
                                             "normal_form": NORMAL_FORM.get(t["name"])} for t in tables}
    fk_cols = {(f["table_name"], f["column_name"]): f for f in fks}
    for col in cols:
        t = by_table.get(col["table_name"])
        if t is None:
            continue
        fk = fk_cols.get((col["table_name"], col["column_name"]))
        t["columns"].append({
            "name": col["column_name"], "type": col["column_type"], "nullable": col["is_nullable"] == "YES",
            "pk": col["column_key"] == "PRI", "unique": col["column_key"] == "UNI",
            "default": col["column_default"], "extra": col["extra"],
            "references": f"{fk['referenced_table_name']}.{fk['referenced_column_name']}" if fk else None,
        })
    for f in fks:
        by_table[f["table_name"]]["foreign_keys"].append(f)
    for ch in checks:
        by_table[ch["table_name"]]["checks"].append({"name": ch["constraint_name"], "clause": ch["check_clause"]})
    for i in idx:
        by_table[i["table_name"]]["indexes"].append(i)
    for u in uniques:
        by_table[u["table_name"]].setdefault("keys", []).append(u)

    src = _source_objects()
    routines = rows(c.db, """SELECT routine_name AS name, LOWER(routine_type) AS kind, data_type AS returns
                               FROM information_schema.routines WHERE routine_schema = :db ORDER BY routine_type, routine_name""",
                    {"db": db})
    triggers = [v for v in src.values() if v["kind"] == "trigger"]
    for tr in triggers:
        m = re.search(r"(BEFORE|AFTER)\s+(INSERT|UPDATE|DELETE)\s+ON\s+`?(\w+)", tr["sql"], re.I)
        if m:
            tr.update(timing=m.group(1).upper(), event=m.group(2).upper(), table=m.group(3))
    for r in routines:
        r.update({k: src.get(r["name"], {}).get(k) for k in ("sql", "comment")})
    views = [{**v, "rows": None} for v in src.values() if v["kind"] == "view"]

    return {
        "database": db,
        "version": c.db.execute(text("SELECT VERSION()")).scalar(),
        "tables": [by_table[t["name"]] for t in base],
        "views": views,
        "triggers": triggers,
        "routines": routines,
        "relationships": [
            {"name": "MANAGES", "from": "Users", "to": "Laboratories", "card": "1 : N", "fk": "Laboratories.incharge_id"},
            {"name": "HAS", "from": "Laboratories", "to": "Equipment", "card": "1 : N", "fk": "Equipment.lab_id"},
            {"name": "EXPERIENCES", "from": "Equipment", "to": "Failure_Reports", "card": "1 : N", "fk": "Failure_Reports.equipment_id"},
            {"name": "REPORTS", "from": "Users", "to": "Failure_Reports", "card": "1 : N", "fk": "Failure_Reports.reported_by"},
            {"name": "RESOLVED_BY", "from": "Failure_Reports", "to": "Repairs", "card": "1 : N", "fk": "Repairs.failure_id"},
            {"name": "PERFORMS", "from": "Technicians", "to": "Repairs", "card": "1 : N", "fk": "Repairs.technician_id"},
            {"name": "EMPLOYS", "from": "Vendors", "to": "Technicians", "card": "1 : N", "fk": "Technicians.vendor_id"},
            {"name": "USES", "from": "Repairs", "to": "Spare_Parts", "card": "M : N", "fk": "Repair_Parts"},
        ],
    }


def _relation_names(c: Ctx) -> set[str]:
    return {r["n"] for r in rows(c.db, "SELECT table_name AS n FROM information_schema.tables WHERE table_schema = :db",
                                 {"db": _schema(c)})}


HIDDEN_COLUMNS = {"password_hash"}


@router.get("/relations/{name}")
def relation_rows(name: str, c: Ctx = Depends(ctx), page: int = Query(1, ge=1), size: int = Query(25, ge=5, le=100),
                  sort: str | None = None, desc: bool = False):
    actual = {n.lower(): n for n in _relation_names(c)}.get(name.lower())
    if actual is None:                            # whitelist: identifiers can't be bound parameters
        raise HTTPException(404, "No such table or view")
    name = actual
    cols = [r["c"] for r in rows(c.db, """SELECT column_name AS c FROM information_schema.columns
                                            WHERE table_schema = :db AND table_name = :t ORDER BY ordinal_position""",
                                 {"db": _schema(c), "t": name})]
    visible = [col for col in cols if col not in HIDDEN_COLUMNS]
    order = sort if sort in cols else cols[0]
    total = c.db.execute(text(f"SELECT COUNT(*) FROM `{name}`")).scalar()
    select = ", ".join(f"`{col}`" for col in visible)
    data = rows(c.db, f"SELECT {select} FROM `{name}` ORDER BY `{order}` {'DESC' if desc else 'ASC'} "
                      f"LIMIT :limit OFFSET :offset", {"limit": size, "offset": (page - 1) * size})
    return {"name": name, "columns": visible, "hidden": [c_ for c_ in cols if c_ in HIDDEN_COLUMNS],
            "total": total, "page": page, "size": size, "rows": data}


@router.get("/activity")
def activity(c: Ctx = Depends(ctx), limit: int = Query(40, ge=5, le=200)):
    """The trigger-maintained audit log, newest first."""
    return rows(c.db, """SELECT a.audit_id, a.failure_id, a.action, a.old_value, a.new_value, a.performed_at, a.remarks,
                                u.name AS performed_by, u.role, e.equipment_name
                           FROM Failure_Audit a
                           LEFT JOIN Users u ON u.user_id = a.performed_by
                           JOIN Failure_Reports f ON f.failure_id = a.failure_id
                           JOIN Equipment e ON e.equipment_id = f.equipment_id
                          ORDER BY a.performed_at DESC, a.audit_id DESC LIMIT :n""", {"n": limit})


@router.get("/mongo")
def mongo_overview(c: Ctx = Depends(ctx)):
    if not mongo.available():
        return {"available": False, "collections": []}
    m = mongo.mdb()
    out = []
    for name in ("failure_nlp", "technician_notes", "diagnostic_logs", "photos.files"):
        coll = m[name]
        sample = coll.find_one(sort=[("_id", -1)])
        if sample:
            sample = {k: (str(v) if k == "_id" else v) for k, v in sample.items()}
        out.append({"name": name, "count": coll.estimated_document_count(),
                    "indexes": [{"name": ix["name"], "keys": list(ix["key"].keys())} for ix in coll.list_indexes()],
                    "links_by": [k for k in ("failure_id", "equipment_id", "repair_id") if sample and k in sample]
                                or (["metadata.failure_id"] if name == "photos.files" else []),
                    "sample": sample})
    return {"available": True, "database": config.MONGO_DB, "collections": out}


# ------------------------------------------------------------ integrity tests
# Each test runs a statement that a rule must refuse, inside a transaction
# that is always rolled back. Nothing is ever saved.
INTEGRITY_TESTS = [
    {"id": "unique-serial", "rule": "UNIQUE uq_equipment_serial", "kind": "Key constraint",
     "title": "Register a second instrument with an existing serial number",
     "sql": """INSERT INTO Equipment (lab_id, equipment_name, category, manufacturer, model_number, serial_number, purchase_date)
SELECT lab_id, 'Duplicate unit', category, manufacturer, model_number, serial_number, purchase_date
  FROM Equipment ORDER BY equipment_id LIMIT 1"""},
    {"id": "fk-lab", "rule": "FOREIGN KEY fk_equipment_lab", "kind": "Referential integrity",
     "title": "Put equipment in a laboratory that does not exist",
     "sql": """INSERT INTO Equipment (lab_id, equipment_name, category, manufacturer, model_number, serial_number, purchase_date)
VALUES (99999, 'Ghost scope', 'Oscilloscope', 'Rigol', 'DS1054Z', 'TEST-FK-0001', '2024-01-10')"""},
    {"id": "restrict-lab", "rule": "ON DELETE RESTRICT (fk_equipment_lab)", "kind": "Referential integrity",
     "title": "Delete a laboratory that still owns equipment",
     "sql": "DELETE FROM Laboratories WHERE lab_id = (SELECT lab_id FROM Equipment ORDER BY equipment_id LIMIT 1)"},
    {"id": "check-warranty", "rule": "CHECK ck_equipment_warranty", "kind": "Domain constraint",
     "title": "Warranty that ends before the purchase date",
     "sql": """INSERT INTO Equipment (lab_id, equipment_name, category, manufacturer, model_number, serial_number,
                       purchase_date, warranty_expiry)
VALUES (1, 'Backdated DMM', 'Digital Multimeter', 'Fluke', '87V', 'TEST-CHK-0001', '2025-06-01', '2024-06-01')"""},
    {"id": "check-tech", "rule": "CHECK ck_technicians_vendor", "kind": "Domain constraint",
     "title": "Internal technician who belongs to a vendor",
     "sql": """INSERT INTO Technicians (name, specialization, contact_number, technician_type, vendor_id)
VALUES ('Test Person', 'Electrical', '+91 80 5550 0000', 'internal', 1)"""},
    {"id": "check-cost", "rule": "CHECK ck_repairs_cost", "kind": "Domain constraint",
     "title": "Repair with a negative cost",
     "sql": "UPDATE Repairs SET repair_cost = -500 WHERE repair_id = (SELECT MIN(repair_id) FROM (SELECT repair_id FROM Repairs) r)"},
    {"id": "check-dates", "rule": "CHECK ck_repairs_dates", "kind": "Domain constraint",
     "title": "Repair finished before it started",
     "sql": """UPDATE Repairs SET completion_date = start_date - INTERVAL 3 DAY
 WHERE repair_id = (SELECT MIN(repair_id) FROM (SELECT repair_id FROM Repairs WHERE completion_date IS NOT NULL) r)"""},
    {"id": "trg-retired", "rule": "TRIGGER trg_fr_before_insert", "kind": "Business rule (trigger)",
     "title": "Report a failure on retired equipment",
     "sql": """INSERT INTO Failure_Reports (equipment_id, reported_by, reported_date, failure_type, description, severity)
SELECT equipment_id, 1, CURDATE(), 'other', 'Testing the retired-equipment rule', 'low'
  FROM Equipment WHERE equipment_status = 'retired' LIMIT 1"""},
    {"id": "trg-duplicate-open", "rule": "TRIGGER trg_fr_before_insert", "kind": "Business rule (trigger)",
     "title": "File a second open report of the same type on one instrument",
     "sql": """INSERT INTO Failure_Reports (equipment_id, reported_by, reported_date, failure_type, description, severity)
SELECT equipment_id, reported_by, CURDATE(), failure_type, 'Same fault reported again', 'low'
  FROM Failure_Reports WHERE report_status IN ('reported','assigned','in_progress') LIMIT 1"""},
    {"id": "trg-second-repair", "rule": "TRIGGER trg_repair_before_insert", "kind": "Business rule (trigger)",
     "title": "Assign a second technician while a repair is still active",
     "sql": """INSERT INTO Repairs (failure_id, technician_id, start_date)
SELECT failure_id, technician_id, CURDATE() FROM Repairs WHERE completion_date IS NULL LIMIT 1"""},
    {"id": "trg-close-active", "rule": "TRIGGER trg_fr_before_update", "kind": "Business rule (trigger)",
     "title": "Close a report while its repair is in progress",
     "sql": """UPDATE Failure_Reports SET report_status = 'closed'
 WHERE failure_id = (SELECT failure_id FROM (SELECT failure_id FROM Failure_Reports WHERE report_status = 'in_progress' LIMIT 1) f)"""},
    {"id": "trg-reopen", "rule": "TRIGGER trg_fr_before_update", "kind": "Business rule (trigger)",
     "title": "Reopen a closed report",
     "sql": """UPDATE Failure_Reports SET report_status = 'reported'
 WHERE failure_id = (SELECT failure_id FROM (SELECT failure_id FROM Failure_Reports WHERE report_status = 'closed' LIMIT 1) f)"""},
    {"id": "cascade", "rule": "ON DELETE CASCADE (Repairs, Repair_Parts, Failure_Audit)", "kind": "Cascade (allowed)",
     "title": "Delete one closed report and watch its dependants go with it",
     "expect_success": True,
     "sql": """DELETE FROM Failure_Reports
 WHERE failure_id = (SELECT failure_id FROM (SELECT f.failure_id FROM Failure_Reports f JOIN Repairs r ON r.failure_id = f.failure_id
                    JOIN Repair_Parts p ON p.repair_id = r.repair_id WHERE f.report_status = 'closed' LIMIT 1) x)"""},
]

_COUNT_SQL = """SELECT (SELECT COUNT(*) FROM Failure_Reports) AS Failure_Reports, (SELECT COUNT(*) FROM Repairs) AS Repairs,
                       (SELECT COUNT(*) FROM Repair_Parts) AS Repair_Parts, (SELECT COUNT(*) FROM Failure_Audit) AS Failure_Audit"""


@router.get("/integrity")
def integrity_list(c: Ctx = Depends(ctx)):
    return [{k: t.get(k) for k in ("id", "title", "rule", "kind", "sql", "expect_success")} for t in INTEGRITY_TESTS]


@router.post("/integrity/{test_id}/run")
def integrity_run(test_id: str, c: Ctx = Depends(ctx)):
    test = next((t for t in INTEGRITY_TESTS if t["id"] == test_id), None)
    if test is None:
        raise HTTPException(404, "No such test")
    c.db.commit()
    c.db.execute(text("START TRANSACTION"))
    before = rows(c.db, _COUNT_SQL)[0] if test.get("expect_success") else None
    result = {"id": test_id, "sql": test["sql"], "rolled_back": True}
    try:
        res = c.db.execute(text(test["sql"]))
        result.update(blocked=False, rows_affected=res.rowcount)
        if before is not None:
            after = rows(c.db, _COUNT_SQL)[0]
            result["cascade"] = [{"table": k, "before": before[k], "after": after[k]} for k in before]
    except DBAPIError as e:
        args = getattr(e.orig, "args", ())
        result.update(blocked=True, mysql_code=args[0] if args else None,
                      message=args[1] if len(args) > 1 else str(e.orig))
    finally:
        c.db.rollback()
    return result


# ------------------------------------------------------------ explain
@router.post("/explain/{qid}")
def explain(qid: int, c: Ctx = Depends(ctx)):
    from .insights import _showcase
    q = next((q for q in _showcase() if q["id"] == qid), None)
    if q is None:
        raise HTTPException(404, "No such query")
    if q["sql"].lstrip().upper().startswith("CALL"):
        return {"plan": "EXPLAIN does not apply to CALL; the procedure's own statements are planned when it runs."}
    plan = c.db.execute(text(f"EXPLAIN FORMAT=TREE {q['sql']}")).scalar()
    return {"plan": plan}
