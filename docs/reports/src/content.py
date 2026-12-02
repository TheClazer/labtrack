"""LabTrack facts shared by several documents (taken from the SRS, the synopsis and the code)."""
from pathlib import Path

from common import DATA, val

ROOT = Path(r"D:\Work\harshadbms")
C = DATA["counts"]
X = DATA["extra"]
MONGO = DATA.get("mongo", {})
MYSQL_VER = DATA["version"]


def rows_of(key):
    return X[key]["rows"]


def first(key):
    return X[key]["rows"][0][0]


# ---------------------------------------------------------------- requirements
HARDWARE = [
    ["Component", "Minimum requirement", "Recommended"],
    ["Processor", "64-bit dual-core, 2 GHz or equivalent", "Quad-core or better"],
    ["Memory (RAM)", "4 GB for MySQL, MongoDB and the FastAPI server together", "8 GB or more"],
    ["Storage", "10 GB free (MySQL and MongoDB data, Python and Node environments)", "Same; SSD preferred"],
    ["Operating system", "64-bit Windows, Linux or macOS", "Same"],
    ["Camera", "Optional: photographing faulty equipment or equipment tags", "Phone camera"],
    ["Network", "Internet or campus LAN; 127.0.0.1 works for the demo", "Campus LAN"],
    ["Client device", "Any PC, laptop or phone with a current browser", "Same"],
]

SOFTWARE = [
    ["Layer", "Software", "Purpose"],
    ["Operating system", "Windows 10/11, Linux or macOS", "Runs the servers (developed on Windows 11)"],
    ["Relational DBMS (primary)", f"MySQL {MYSQL_VER} (InnoDB, utf8mb4)",
     "10 tables, keys, CHECK constraints, 12 views, 4 functions, 9 procedures, 9 triggers"],
    ["Document DBMS (secondary)", "MongoDB 9.0 with GridFS",
     "failure_nlp, technician_notes, diagnostic_logs and photos, linked by failure_id / equipment_id"],
    ["Back end", "Python 3.11, FastAPI 0.115, SQLAlchemy 2.0, PyMySQL, PyMongo 4.10, Pydantic 2.10, bcrypt, PyJWT",
     "REST API, ORM for CRUD, stored-procedure calls, validation, sign-in"],
    ["NLP", "spaCy 3.8 (blank English pipeline + EntityRuler)", "Component / symptom extraction and fault classification"],
    ["Data processing", "Pandas 2.2, NumPy", "MTBF, MTTR, downtime, cost trends, watch list"],
    ["Front end", "React 19, Vite, React Router, Recharts (being built)", "Screens for reporting, repairs, dashboards"],
    ["Tools", "Visual Studio Code, Git and GitHub, MySQL Workbench", "Development, inspection, version control"],
    ["Testing", "Integrity tests (/api/db/integrity), EXPLAIN plans, Query Lab", "Constraint and trigger checks; query plans"],
]

FUNCTIONAL = [
    ["ID", "Requirement", "Implemented by"],
    ["FR-1", "Role-based access for lab users (student, faculty, lab assistant), technicians, lab incharges and administrators.",
     "POST /api/auth/login (JWT); require() role checks"],
    ["FR-2", "Administrators manage laboratory, equipment, technician, vendor, spare-part and user records.",
     "/api/labs, /api/equipment, /api/technicians, /api/vendors, /api/parts, /api/users"],
    ["FR-3", "Lab users report a failure with a description, severity and optional photographs.",
     "POST /api/failures; sp_report_failure; GridFS"],
    ["FR-4", "Each failure is recorded against the equipment, the reporting user and the date.",
     "Failure_Reports (equipment_id, reported_by, reported_date)"],
    ["FR-5", "NLP extracts the faulty component, symptoms and fault category from descriptions and technician notes.",
     "app/nlp.py analyse(); failure_nlp; technician_notes.nlp"],
    ["FR-6", "Repeated or similar failures on the same equipment or model are detected and flagged.",
     "similar_failures(); v_repeat_failure_alerts; sp_repeat_failures"],
    ["FR-7", "Lab incharges assign failure reports to internal technicians or external (vendor) technicians.",
     "POST /api/failures/{id}/assign; sp_assign_failure"],
    ["FR-8", "Technicians record repair actions, spare parts used, repair cost, completion date and outcome.",
     "POST /api/repairs/{id}/complete; Repair_Parts; sp_complete_repair"],
    ["FR-9", "Equipment status (working, under repair, out of service, retired) and report status are tracked from reporting to closure.",
     "trg_fr_*, trg_repair_* triggers; sp_start_repair; sp_close_failure"],
    ["FR-10", "Alerts for warranty expiry and for equipment with repeated failures.",
     "GET /api/alerts; v_warranty_alerts; v_repeat_failure_alerts"],
    ["FR-11", "Structured data in MySQL; notes, logs, photos and NLP tags in MongoDB, linked by equipment_id and failure_id.",
     "app/mongo.py; failure detail API"],
    ["FR-12", "Search and filter by laboratory, category, model, failure type, technician, vendor and date.",
     "GET /api/failures, GET /api/equipment"],
    ["FR-13", "Dashboards: failure trends, downtime, repair cost, MTBF / MTTR, spare-part use, equipment health per lab.",
     "GET /api/analytics/summary (Pandas); v_lab_health; v_part_consumption"],
    ["FR-14", "Audit trail of who reported, assigned and closed each failure.",
     "Failure_Audit, written only by triggers; GET /api/db/activity"],
]

NONFUNCTIONAL = [
    ["Quality", "Requirement and how it is met"],
    ["Performance", "Queries return within 2 to 3 seconds; 13 secondary indexes (including a FULLTEXT index on descriptions) on the "
                    "common filters; aggregates computed in SQL views; EXPLAIN FORMAT=TREE available for every showcase query."],
    ["Scalability", "New laboratories, equipment and years are new rows, not new columns; surrogate AUTO_INCREMENT keys; analytics "
                    "parameterised by laboratory, category and period."],
    ["Data integrity", "Primary, foreign, UNIQUE (e.g. equipment serial_number), CHECK and NOT NULL rules declared in MySQL; ON DELETE "
                       "RESTRICT / CASCADE / SET NULL; triggers enforce the report life cycle; procedures run as transactions."],
    ["Security", "bcrypt password hashes; JWT bearer tokens; role checks on every route; parameterised queries; least-privilege MySQL "
                 "account; vendor and technician contact details shown only to incharge and admin; trigger-written audit trail."],
    ["Maintainability", "3NF schema; schema, routines and views kept in numbered SQL files; the ORM maps tables but does not create them."],
    ["Usability", "Search and filter screens; current status and full repair history per equipment; plain-language error messages "
                  "translated from MySQL error codes and trigger messages."],
    ["Reliability", "Stored procedures use EXIT HANDLER ... ROLLBACK; if MongoDB is unreachable the relational features keep "
                    "working and document features answer HTTP 503."],
    ["Privacy", "Sample data uses fictitious names and .test e-mail domains; password_hash is hidden by the data browser."],
]

# ---------------------------------------------------------------- relations
# (name, [(attr, kind)], purpose)  kind: P=PK, F=FK, PF=both, ''=plain, E=extension
RELATIONS = [
    ("Users", [("user_id", "P"), ("name", ""), ("email", ""), ("department", ""), ("role", ""), ("password_hash", "E"), ("created_at", "E")],
     "Lab users, technicians, incharges, administrators"),
    ("Laboratories", [("lab_id", "P"), ("lab_name", ""), ("department", ""), ("building", ""), ("room_number", ""), ("incharge_id", "F")],
     "College laboratories and their incharge"),
    ("Equipment", [("equipment_id", "P"), ("lab_id", "F"), ("equipment_name", ""), ("category", ""), ("manufacturer", ""),
                   ("model_number", ""), ("serial_number", ""), ("purchase_date", ""), ("warranty_expiry", ""), ("equipment_status", "")],
     "Each instrument or computer"),
    ("Failure_Reports", [("failure_id", "P"), ("equipment_id", "F"), ("reported_by", "F"), ("reported_date", ""), ("failure_type", ""),
                         ("description", ""), ("severity", ""), ("report_status", "")], "Reported faults"),
    ("Vendors", [("vendor_id", "P"), ("vendor_name", ""), ("contact_email", ""), ("contact_number", ""), ("address", "")],
     "External service firms"),
    ("Technicians", [("technician_id", "P"), ("name", ""), ("specialization", ""), ("contact_number", ""), ("technician_type", ""),
                     ("vendor_id", "F"), ("user_id", "FE")], "Internal and vendor technicians"),
    ("Repairs", [("repair_id", "P"), ("failure_id", "F"), ("technician_id", "F"), ("start_date", ""), ("completion_date", ""),
                 ("action_taken", ""), ("repair_cost", ""), ("repair_outcome", "")], "Repair attempts on a report"),
    ("Spare_Parts", [("part_id", "P"), ("part_name", ""), ("part_number", ""), ("unit_cost", "")], "Spare-part catalogue"),
    ("Repair_Parts", [("repair_id", "PF"), ("part_id", "PF"), ("quantity_used", "")], "Parts used in a repair (M:N)"),
    ("Failure_Audit", [("audit_id", "P"), ("failure_id", "F"), ("action", ""), ("old_value", ""), ("new_value", ""),
                       ("performed_by", "F"), ("performed_at", ""), ("remarks", "")], "Trigger-written history (extension)"),
]

PKS = {"Users": "user_id", "Laboratories": "lab_id", "Equipment": "equipment_id", "Failure_Reports": "failure_id",
       "Vendors": "vendor_id", "Technicians": "technician_id", "Repairs": "repair_id", "Spare_Parts": "part_id",
       "Repair_Parts": "(repair_id, part_id)", "Failure_Audit": "audit_id"}
FKS_OF = {"Users": "-", "Laboratories": "incharge_id", "Equipment": "lab_id", "Failure_Reports": "equipment_id, reported_by",
          "Vendors": "-", "Technicians": "vendor_id, user_id", "Repairs": "failure_id, technician_id", "Spare_Parts": "-",
          "Repair_Parts": "repair_id, part_id", "Failure_Audit": "failure_id, performed_by"}


def attr_markup(attrs):
    out = []
    for a, k in attrs:
        if "P" in k:
            out.append(f"__{a}__")
        elif "F" in k:
            out.append(f"~~{a}~~")
        else:
            out.append(a)
    return ", ".join(out)


def relation_table(rows_col=False):
    hdr = ["Table", "Attributes (underlined = primary key, italic = foreign key)"] + (["Rows"] if rows_col else [])
    t = [hdr]
    for name, attrs, _ in RELATIONS:
        r = [name, attr_markup(attrs)]
        if rows_col:
            r.append(str(C[name]))
        t.append(r)
    return t


# ---------------------------------------------------------------- integrity tests (database.py INTEGRITY_TESTS)
INTEGRITY = [
    ["unique-serial", "Register a second instrument with an existing serial number", "UNIQUE uq_equipment_serial", "Refused: MySQL 1062 (duplicate entry)"],
    ["fk-lab", "Put equipment in a laboratory that does not exist", "FOREIGN KEY fk_equipment_lab", "Refused: 1452 (no parent row)"],
    ["restrict-lab", "Delete a laboratory that still owns equipment", "ON DELETE RESTRICT (fk_equipment_lab)", "Refused: 1451 (row is referenced)"],
    ["check-warranty", "Warranty that ends before the purchase date", "CHECK ck_equipment_warranty", "Refused: 3819 (check violated)"],
    ["check-tech", "Internal technician who belongs to a vendor", "CHECK ck_technicians_vendor", "Refused: 3819"],
    ["check-cost", "Repair with a negative cost", "CHECK ck_repairs_cost", "Refused: 3819"],
    ["check-dates", "Repair finished before it started", "CHECK ck_repairs_dates", "Refused: 3819"],
    ["trg-retired", "Report a failure on retired equipment", "TRIGGER trg_fr_before_insert", "1644: 'Cannot report a failure on retired equipment'"],
    ["trg-duplicate-open", "File a second open report of the same type on one instrument", "TRIGGER trg_fr_before_insert",
     "1644: 'An open report of this failure type already exists for this equipment'"],
    ["trg-second-repair", "Assign a second technician while a repair is still active", "TRIGGER trg_repair_before_insert",
     "1644: 'This report already has an active repair'"],
    ["trg-close-active", "Close a report while its repair is in progress", "TRIGGER trg_fr_before_update",
     "1644: 'Finish the active repair before closing this report'"],
    ["trg-reopen", "Reopen a closed report", "TRIGGER trg_fr_before_update", "1644: 'A closed failure report cannot be reopened'"],
    ["cascade", "Delete one closed report and watch its dependants go with it", "ON DELETE CASCADE (Repairs, Repair_Parts, Failure_Audit)",
     "Allowed: dependant rows removed (before/after counts shown)"],
]


def readonly_checks():
    """Checks that only read the live database (run by fetch_data.py)."""
    def r(k):
        return rows_of(k)[0]
    out = [
        ["R1", "Every failure report has exactly one 'reported' audit row", f"{r('chk_reported_audit')[0]} reports", f"{r('chk_reported_audit')[1]} rows"],
        ["R2", "Every repair produced one 'assigned' audit row", f"{r('chk_assigned_audit')[0]} repairs", f"{r('chk_assigned_audit')[1]} rows"],
        ["R3", "Every completed repair produced one 'repair_completed' row", f"{r('chk_completed_audit')[0]} completed", f"{r('chk_completed_audit')[1]} rows"],
        ["R4", "Every closed report produced one 'closed' row", f"{r('chk_closed_audit')[0]} closed", f"{r('chk_closed_audit')[1]} rows"],
        ["R5", "No repair finishes before it starts (ck_repairs_dates)", "0", str(r("chk_bad_dates")[0])],
        ["R6", "Outcome is 'pending' exactly when completion_date is NULL (ck_repairs_outcome)", "0", str(r("chk_pending_outcome")[0])],
        ["R7", "External technicians have a vendor, internal ones do not (ck_technicians_vendor)", "0", str(r("chk_ext_no_vendor")[0])],
        ["R8", "Serial numbers are unique (uq_equipment_serial)", f"{r('chk_serials')[0]} distinct", f"{r('chk_serials')[1]} distinct"],
        ["R9", "At most one active repair per report (trg_repair_before_insert)", "0", str(r("chk_active_repairs")[0])],
        ["R10", "No two open reports of one type on one instrument (trg_fr_before_insert)", "0", str(r("chk_dup_open")[0])],
        ["R11", "No open report on retired equipment", "0", str(r("chk_retired_open")[0])],
        ["R12", "Lossless join: Repairs with report, equipment, lab, technician", f"{C['Repairs']} rows", f"{r('chk_join_repairs')[0]} rows"],
        ["R13", "Lossless join: Repair_Parts with Repairs and Spare_Parts", f"{C['Repair_Parts']} rows", f"{r('chk_join_rp')[0]} rows"],
    ]
    for row in out:
        row.append("PASS" if row[2].split()[0] == row[3].split()[0] else "FAIL")
    return out


def counts_sentence():
    return (f"{C['Laboratories']} laboratories, {C['Equipment']} equipment items, {C['Users']} users, {C['Failure_Reports']} failure "
            f"reports, {C['Repairs']} repairs, {C['Repair_Parts']} repair-part lines, {C['Spare_Parts']} spare parts, "
            f"{C['Technicians']} technicians, {C['Vendors']} vendors and {C['Failure_Audit']} audit rows")


def result_table(q, limit=6, max_chars=48):
    r = q["result"]
    hdr = list(r["columns"])
    rows = []
    for row in r["rows"][:limit]:
        cells = []
        for v in row:
            s = val(v)
            if len(s) > max_chars:
                s = s[: max_chars - 3] + "..."
            cells.append(s)
        rows.append(cells)
    return [hdr] + rows, len(r["rows"])


def showcase(qid):
    return next(q for q in DATA["showcase"] if q["id"] == qid)


def sql_file(name):
    return (ROOT / "database" / name).read_text(encoding="utf-8")


def sql_block(name, start, end=None):
    """Text of database/<name> from the line containing `start` up to (not including) the line containing `end`."""
    lines = sql_file(name).splitlines()
    i = next(k for k, ln in enumerate(lines) if start in ln)
    j = next((k for k, ln in enumerate(lines[i + 1:], i + 1) if end and end in ln), len(lines))
    return "\n".join(lines[i:j]).rstrip()


def strip_comments(sql):
    out = []
    for ln in sql.splitlines():
        s = ln
        i = ln.find("--")
        while i != -1:
            if ln[:i].count("'") % 2 == 0:
                s = ln[:i]
                break
            i = ln.find("--", i + 2)
        s = s.rstrip()
        if s.strip():
            out.append(s)
    return "\n".join(out)
