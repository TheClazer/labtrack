"""Read-only collection of real numbers and query outputs from the live LabTrack DB.
Every statement runs inside START TRANSACTION READ ONLY and is rolled back.
Output: data/db_snapshot.json (used by the report generators).
Run with the backend venv (it has pymysql + pymongo):
    D:\\Work\\harshadbms\\backend\\.venv\\Scripts\\python.exe fetch_data.py
"""
import datetime
import decimal
import json
import re
from pathlib import Path
from urllib.parse import unquote, urlparse

import pymysql

ROOT = Path(r"D:\Work\harshadbms")
OUT = Path(__file__).parent / "data" / "db_snapshot.json"


def env():
    vals = {}
    for line in (ROOT / ".env").read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip()
    return vals


def conv(v):
    if isinstance(v, decimal.Decimal):
        return int(v) if v == v.to_integral() else float(v)
    if isinstance(v, datetime.datetime):
        return v.isoformat(sep=" ")
    if isinstance(v, datetime.date):
        return v.isoformat()
    if isinstance(v, bytes):
        return v.decode("utf-8", "replace")
    return v


EXTRA = {
    "role_counts": "SELECT role, COUNT(*) FROM Users GROUP BY role ORDER BY FIELD(role,'admin','incharge','technician','faculty','lab_assistant','student')",
    "status_counts": "SELECT equipment_status, COUNT(*) FROM Equipment GROUP BY equipment_status",
    "report_status_counts": "SELECT report_status, COUNT(*) FROM Failure_Reports GROUP BY report_status",
    "audit_action_counts": "SELECT action, COUNT(*) FROM Failure_Audit GROUP BY action",
    "tech_type_counts": "SELECT technician_type, COUNT(*) FROM Technicians GROUP BY technician_type",
    "labs": "SELECT lab_id, lab_name, department, building, room_number, incharge_id FROM Laboratories ORDER BY lab_id",
    "sample_equipment": "SELECT equipment_id, lab_id, equipment_name, category, manufacturer, model_number, serial_number, purchase_date, warranty_expiry, equipment_status FROM Equipment ORDER BY equipment_id LIMIT 6",
    "sample_failures": "SELECT failure_id, equipment_id, reported_by, reported_date, failure_type, LEFT(description,60), severity, report_status FROM Failure_Reports ORDER BY failure_id LIMIT 6",
    "sample_vendors": "SELECT vendor_id, vendor_name FROM Vendors ORDER BY vendor_id",
    "sample_technicians": "SELECT technician_id, name, specialization, technician_type, vendor_id, user_id IS NOT NULL FROM Technicians ORDER BY technician_id LIMIT 8",
    "sample_repairs": "SELECT repair_id, failure_id, technician_id, start_date, completion_date, LEFT(action_taken,50), repair_cost, repair_outcome FROM Repairs ORDER BY repair_id LIMIT 6",
    "sample_parts": "SELECT part_id, part_name, part_number, unit_cost FROM Spare_Parts ORDER BY part_id LIMIT 8",
    "sample_repair_parts": "SELECT repair_id, part_id, quantity_used FROM Repair_Parts ORDER BY repair_id, part_id LIMIT 6",
    "sample_audit": "SELECT audit_id, failure_id, action, old_value, new_value, performed_by, performed_at, remarks FROM Failure_Audit ORDER BY audit_id LIMIT 6",
    "sample_users": "SELECT user_id, name, department, role FROM Users ORDER BY user_id LIMIT 6",
    "distinct_categories": "SELECT COUNT(DISTINCT category), COUNT(DISTINCT CONCAT(manufacturer,'|',model_number)) FROM Equipment",
    "failure_example": "SELECT f.failure_id, f.equipment_id, e.equipment_name, e.model_number, e.serial_number, l.lab_name, l.building, l.room_number, f.reported_date, f.failure_type, f.severity, f.description, u.name, u.role FROM Failure_Reports f JOIN Equipment e ON e.equipment_id=f.equipment_id JOIN Laboratories l ON l.lab_id=e.lab_id JOIN Users u ON u.user_id=f.reported_by WHERE f.report_status='closed' AND EXISTS (SELECT 1 FROM Repairs r JOIN Repair_Parts rp ON rp.repair_id=r.repair_id WHERE r.failure_id=f.failure_id) ORDER BY f.failure_id LIMIT 1",
    "checks": "SELECT t.table_name, t.constraint_name, cc.check_clause FROM information_schema.table_constraints t JOIN information_schema.check_constraints cc ON cc.constraint_schema=t.constraint_schema AND cc.constraint_name=t.constraint_name WHERE t.table_schema=DATABASE() AND t.constraint_type='CHECK' ORDER BY t.table_name, t.constraint_name",
    "fks": "SELECT k.table_name, k.constraint_name, k.column_name, k.referenced_table_name, k.referenced_column_name, r.update_rule, r.delete_rule FROM information_schema.key_column_usage k JOIN information_schema.referential_constraints r ON r.constraint_schema=k.constraint_schema AND r.constraint_name=k.constraint_name WHERE k.table_schema=DATABASE() AND k.referenced_table_name IS NOT NULL ORDER BY k.table_name",
    "index_count": "SELECT COUNT(*) FROM (SELECT DISTINCT table_name, index_name FROM information_schema.statistics WHERE table_schema=DATABASE()) x",
    "routines": "SELECT routine_type, COUNT(*) FROM information_schema.routines WHERE routine_schema=DATABASE() GROUP BY routine_type",
    "triggers": "SELECT COUNT(*) FROM information_schema.triggers WHERE trigger_schema=DATABASE()",
    "views": "SELECT COUNT(*) FROM information_schema.views WHERE table_schema=DATABASE()",
    "grants": "SHOW GRANTS",
    "date_range": "SELECT MIN(reported_date), MAX(reported_date) FROM Failure_Reports",
    "lab_health": "SELECT lab_name, total_equipment, working, under_repair, out_of_service, retired, health_pct FROM v_lab_health ORDER BY health_pct",
    "equipment_fail_counts": "SELECT COUNT(*) FROM (SELECT equipment_id FROM Failure_Reports GROUP BY equipment_id) x",
    # read-only integrity checks (each returns expected vs actual)
    "chk_reported_audit": "SELECT (SELECT COUNT(*) FROM Failure_Reports), (SELECT COUNT(*) FROM Failure_Audit WHERE action='reported')",
    "chk_assigned_audit": "SELECT (SELECT COUNT(*) FROM Repairs), (SELECT COUNT(*) FROM Failure_Audit WHERE action='assigned')",
    "chk_completed_audit": "SELECT (SELECT COUNT(*) FROM Repairs WHERE completion_date IS NOT NULL), (SELECT COUNT(*) FROM Failure_Audit WHERE action='repair_completed')",
    "chk_closed_audit": "SELECT (SELECT COUNT(*) FROM Failure_Reports WHERE report_status='closed'), (SELECT COUNT(*) FROM Failure_Audit WHERE action='closed')",
    "chk_bad_dates": "SELECT COUNT(*) FROM Repairs WHERE completion_date < start_date",
    "chk_pending_outcome": "SELECT COUNT(*) FROM Repairs WHERE (completion_date IS NULL) <> (repair_outcome='pending')",
    "chk_ext_no_vendor": "SELECT COUNT(*) FROM Technicians WHERE (technician_type='external') <> (vendor_id IS NOT NULL)",
    "chk_serials": "SELECT COUNT(*), COUNT(DISTINCT serial_number) FROM Equipment",
    "chk_active_repairs": "SELECT COUNT(*) FROM (SELECT failure_id FROM Repairs WHERE completion_date IS NULL GROUP BY failure_id HAVING COUNT(*)>1) x",
    "chk_dup_open": "SELECT COUNT(*) FROM (SELECT equipment_id, failure_type FROM Failure_Reports WHERE report_status IN ('reported','assigned','in_progress') GROUP BY equipment_id, failure_type HAVING COUNT(*)>1) x",
    "chk_join_repairs": "SELECT COUNT(*) FROM Repairs r JOIN Failure_Reports f ON f.failure_id=r.failure_id JOIN Equipment e ON e.equipment_id=f.equipment_id JOIN Laboratories l ON l.lab_id=e.lab_id JOIN Technicians t ON t.technician_id=r.technician_id",
    "chk_join_rp": "SELECT COUNT(*) FROM Repair_Parts rp JOIN Repairs r ON r.repair_id=rp.repair_id JOIN Spare_Parts s ON s.part_id=rp.part_id",
    "chk_retired_open": "SELECT COUNT(*) FROM Failure_Reports f JOIN Equipment e ON e.equipment_id=f.equipment_id WHERE e.equipment_status='retired' AND f.report_status IN ('reported','assigned','in_progress')",
    "completed_repairs": "SELECT COUNT(*) FROM Repairs WHERE completion_date IS NOT NULL",
    "unf_example": "SELECT r.failure_id, COUNT(DISTINCT r.repair_id) AS repairs, COUNT(rp.part_id) AS part_lines FROM Repairs r JOIN Repair_Parts rp ON rp.repair_id=r.repair_id GROUP BY r.failure_id HAVING COUNT(DISTINCT r.repair_id)>=2 AND COUNT(rp.part_id)>=2 ORDER BY r.failure_id LIMIT 5",
    "unf_example2": "SELECT r.failure_id, COUNT(DISTINCT r.repair_id) AS repairs FROM Repairs r GROUP BY r.failure_id HAVING COUNT(*)>=2 ORDER BY r.failure_id LIMIT 5",
    "part_lines_per_repair": "SELECT r.failure_id, rp.repair_id, COUNT(*) FROM Repair_Parts rp JOIN Repairs r ON r.repair_id=rp.repair_id GROUP BY rp.repair_id HAVING COUNT(*)>=2 ORDER BY rp.repair_id LIMIT 5",
    "redund": "SELECT (SELECT COUNT(*) FROM Repair_Parts), (SELECT COUNT(DISTINCT part_id) FROM Repair_Parts), (SELECT COUNT(*) FROM Repairs WHERE technician_id IN (SELECT technician_id FROM Technicians WHERE vendor_id IS NOT NULL)), (SELECT COUNT(*) FROM Equipment), (SELECT COUNT(DISTINCT lab_id) FROM Equipment), (SELECT COUNT(*) FROM Failure_Reports), (SELECT COUNT(DISTINCT equipment_id) FROM Failure_Reports), (SELECT COUNT(DISTINCT reported_by) FROM Failure_Reports)",
}


def main():
    e = env()
    u = urlparse(e["DATABASE_URL"].replace("mysql+pymysql", "mysql"))
    conn = pymysql.connect(host=u.hostname, port=u.port or 3306, user=unquote(u.username),
                           password=unquote(u.password or ""), database=u.path.lstrip("/"), charset="utf8mb4")
    cur = conn.cursor()

    def q(sql):
        cur.execute("START TRANSACTION READ ONLY")
        try:
            cur.execute(sql)
            cols = [d[0] for d in cur.description] if cur.description else []
            data = [[conv(x) for x in r] for r in cur.fetchall()]
            while cur.nextset():
                pass
        finally:
            conn.rollback()
        return {"columns": cols, "rows": data}

    snap = {"generated": datetime.datetime.now().isoformat(sep=" ", timespec="seconds")}
    snap["version"] = q("SELECT VERSION()")["rows"][0][0]
    tables = ["Users", "Laboratories", "Equipment", "Failure_Reports", "Vendors", "Technicians", "Repairs",
              "Spare_Parts", "Repair_Parts", "Failure_Audit"]
    snap["counts"] = {t: q(f"SELECT COUNT(*) FROM `{t}`")["rows"][0][0] for t in tables}

    text = (ROOT / "database" / "04_showcase_queries.sql").read_text(encoding="utf-8")
    hdr = re.compile(r"^--\s*Q(\d+)\s*[:.]\s*(.+)$")
    qs, cq = [], None
    for line in text.splitlines():
        m = hdr.match(line.strip())
        if m:
            cq = {"id": int(m.group(1)), "title": m.group(2).strip(), "topic": "", "sql": []}
            qs.append(cq)
            continue
        if cq is None:
            continue
        if line.strip().startswith("-- topic:"):
            cq["topic"] = line.split(":", 1)[1].strip()
            continue
        if line.strip().startswith("-- ----"):
            cq = None
            continue
        cq["sql"].append(line)
    for x in qs:
        x["sql"] = "\n".join(x["sql"]).strip().rstrip(";").strip()
        if x["sql"].upper().startswith("CALL SP_LAB_HEALTH_REPORT"):
            x["note"] = "not executed here (procedure creates a temporary table); output taken from view v_lab_health"
            continue
        try:
            x["result"] = q(x["sql"])
        except Exception as ex:  # noqa: BLE001
            x["error"] = str(ex)
    snap["showcase"] = qs

    snap["extra"] = {}
    for k, sql in EXTRA.items():
        try:
            snap["extra"][k] = q(sql)
        except Exception as ex:  # noqa: BLE001
            snap["extra"][k] = {"error": str(ex)}
    fx = snap["extra"]["failure_example"].get("rows") or []
    fid = fx[0][0] if fx else None
    if fid:
        snap["extra"]["example_audit"] = q(f"SELECT audit_id, action, old_value, new_value, performed_by, performed_at, remarks FROM Failure_Audit WHERE failure_id={int(fid)} ORDER BY audit_id")
        snap["extra"]["example_repairs"] = q(f"SELECT repair_id, technician_id, start_date, completion_date, action_taken, repair_cost, repair_outcome, fn_downtime_days(start_date, completion_date) AS downtime_days FROM Repairs WHERE failure_id={int(fid)}")
        snap["extra"]["example_parts"] = q(f"SELECT rp.repair_id, sp.part_name, sp.part_number, sp.unit_cost, rp.quantity_used FROM Repair_Parts rp JOIN Spare_Parts sp ON sp.part_id=rp.part_id JOIN Repairs r ON r.repair_id=rp.repair_id WHERE r.failure_id={int(fid)}")
    unf = [r for r in snap["extra"]["unf_example"]["rows"] if r[2] >= 3]
    if unf:
        uf = int(unf[-1][0])
        snap["unf_failure_id"] = uf
        snap["extra"]["unf_detail"] = q(f"""SELECT f.failure_id, f.reported_date, f.failure_type, f.severity, f.report_status, f.description,
            e.equipment_id, e.equipment_name, e.category, e.manufacturer, e.model_number, e.serial_number,
            l.lab_id, l.lab_name, l.building, l.room_number, ui.name AS incharge, u.user_id, u.name AS reporter, u.role
            FROM Failure_Reports f JOIN Equipment e ON e.equipment_id=f.equipment_id JOIN Laboratories l ON l.lab_id=e.lab_id
            JOIN Users u ON u.user_id=f.reported_by LEFT JOIN Users ui ON ui.user_id=l.incharge_id WHERE f.failure_id={uf}""")
        snap["extra"]["unf_repairs"] = q(f"""SELECT r.repair_id, r.start_date, r.completion_date, r.repair_outcome, r.repair_cost,
            t.technician_id, t.name, t.technician_type, v.vendor_id, v.vendor_name
            FROM Repairs r JOIN Technicians t ON t.technician_id=r.technician_id LEFT JOIN Vendors v ON v.vendor_id=t.vendor_id
            WHERE r.failure_id={uf} ORDER BY r.repair_id""")
        snap["extra"]["unf_parts"] = q(f"""SELECT rp.repair_id, sp.part_id, sp.part_name, sp.part_number, sp.unit_cost, rp.quantity_used
            FROM Repair_Parts rp JOIN Spare_Parts sp ON sp.part_id=rp.part_id JOIN Repairs r ON r.repair_id=rp.repair_id
            WHERE r.failure_id={uf} ORDER BY rp.repair_id, sp.part_id""")
    try:
        from pymongo import MongoClient
        cl = MongoClient(e.get("MONGO_URI", "mongodb://localhost:27017"), serverSelectionTimeoutMS=2500)
        m = cl[e.get("MONGO_DB", "labtrack")]
        snap["mongo"] = {c: m[c].count_documents({}) for c in ("failure_nlp", "technician_notes", "diagnostic_logs", "photos.files")}

        def one(coll, flt):
            d = m[coll].find_one(flt, {"_id": 0})
            return json.loads(json.dumps(d, default=str)) if d else None
        snap["mongo_sample_nlp"] = one("failure_nlp", {"failure_id": fid} if fid else {})
        snap["mongo_sample_diag"] = one("diagnostic_logs", {})
        snap["mongo_sample_note"] = one("technician_notes", {})
        snap["mongo_top_components"] = list(m.failure_nlp.aggregate([
            {"$unwind": "$components"}, {"$group": {"_id": "$components", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}}, {"$limit": 8}]))
        snap["mongo_categories"] = list(m.failure_nlp.aggregate([
            {"$group": {"_id": "$fault_category", "count": {"$sum": 1}}}, {"$sort": {"count": -1}}]))
    except Exception as ex:  # noqa: BLE001
        snap["mongo_error"] = str(ex)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(snap, indent=1, default=str), encoding="utf-8")
    print("ok", snap["counts"], snap.get("mongo"), snap.get("mongo_error"))


if __name__ == "__main__":
    main()
