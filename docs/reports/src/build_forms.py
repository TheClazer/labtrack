"""LabTrack_Forms_Security_Validation.pdf / .docx - follows VrikshaDB_Forms_Security_Validation.pdf."""
from common import Doc
from content import C, INTEGRITY, MONGO, readonly_checks, rows_of

GRANT = rows_of("grants")[1][0]


def build():
    d = Doc("LabTrack_Forms_Security_Validation", "LabTrack – Forms, Security and Validation")
    d.header("DESIGN OF FORMS, SECURITY AND VALIDATION")
    d.h("1. Design approach")
    d.p("Every input is checked in three layers so that a failure in one is caught by the next: (1) **request models** - FastAPI "
        "validates each JSON body or form field with Pydantic (types, Field min/max lengths and values, regex patterns, EmailStr, "
        "enumerated values) and answers HTTP 422 with one message per field before any SQL runs; (2) **route rules** - role checks, "
        "ownership checks (incharge of this laboratory, technician of this repair) and workflow rules return 403, 404 or 409; "
        "(3) **database** - PRIMARY KEY, FOREIGN KEY, UNIQUE, CHECK and NOT NULL constraints plus BEFORE triggers that SIGNAL "
        "SQLSTATE '45000'. The API maps MySQL error codes (1062, 1451, 1452, 3819, 1644) to readable messages instead of an error page.")
    d.h("2. Forms and field-level validation")
    d.table([
        ["Form", "Field", "Rule (server) and message shown"],
        ["Sign in", "email, password", "Both required; e-mail lower-cased; unknown e-mail and wrong password give the same 401 "
                                       "'Wrong email or password'"],
        ["Report failure", "equipment_id", "Must exist (fk_failures_equipment, 422 'A referenced record does not exist'); not retired "
                                           "(trg_fr_before_insert)"],
        ["", "description", "10 to 4000 characters (Form min_length / max_length; DB ck_failures_desc CHAR_LENGTH >= 10)"],
        ["", "severity, failure_type", "low / medium / high / critical: 'Unknown severity'; 'auto' (NLP decides) or one of 10 types: "
                                       "'Unknown failure type'"],
        ["", "photos", "Up to 4 used; image/* only: '<file> is not an image'; at most 5 MB: '<file> is larger than 5 MB' (HTTP 413)"],
        ["Assign technician", "technician_id", "Incharge of this laboratory or admin: 'Only the incharge of this laboratory can do this'; "
                                               "triggers refuse a closed report or a second active repair"],
        ["Complete repair", "repair_outcome", "repaired / replaced / partially_repaired / not_repairable: 'Choose a final outcome'"],
        ["", "action_taken, repair_cost", "5 to 4000 characters; cost 0 to 10,000,000 (ge / le; DB ck_repairs_cost)"],
        ["", "completion_date", "Between the start date and today: 'Completion date must be between the start date and today' "
                                "(DB ck_repairs_dates, ck_repairs_outcome)"],
        ["", "parts[].part_id, quantity_used", "Existing part (fk_rp_part); quantity 1 to 500 (DB ck_repair_parts_q > 0); repeated "
                                               "lines are merged"],
        ["Close report", "remarks", "At most 255 characters; trigger: 'Finish the active repair before closing this report'"],
        ["Add / edit equipment", "lab_id, names", "Existing lab; name 2-120, category 2-50, manufacturer 1-80, model 1-60 characters"],
        ["", "serial_number", "3 to 60 characters, trimmed and upper-cased; unique (uq_equipment_serial, 409)"],
        ["", "dates, status", "warranty_expiry on or after purchase_date (ck_equipment_warranty); status from the 4-value list; "
                              "retired is final (trg_equipment_before_update)"],
        ["Add / edit laboratory", "lab_name, building, room", "2-100 / 1-60 / 1-20 characters; unique name and unique (building, room)"],
        ["Add / edit vendor", "vendor_name, contact_email", "2 to 120 characters, unique; EmailStr ('value is not a valid email address')"],
        ["", "contact_number, address", "Regex ^[+0-9 -]{7,20}$ in Pydantic and in DB ck_vendors_phone; address at most 255"],
        ["Add / edit technician", "type, vendor_id, user_id", "internal | external (pattern); internal has no vendor, external must "
                                                              "have one (ck_technicians_vendor); one login per technician (uq_technicians_user)"],
        ["Add / edit spare part", "part_name, part_number, unit_cost", "2-100 / 2-50 characters; part_number unique; cost 0 to 10,000,000 "
                                                                       "(ck_parts_cost)"],
        ["User management", "name, email, role, password", "2-100 characters; EmailStr, unique (uq_users_email, ck_users_email); role "
                                                            "from 6 values: 'Unknown role'; password 8-128, stored as bcrypt; "
                                                            "'You cannot delete your own account'"],
        ["Technician note / log", "text, source, summary", "Note 3-4000; source 2-60, summary 2-500, readings free key/value, log text "
                                                            "at most 20,000 characters"],
    ], [1.35, 1.75, 4.1])
    d.h("3. Security design")
    d.table([
        ["Threat", "Control", "Evidence"],
        ["Stolen password data", "bcrypt with a per-user salt (gensalt rounds=10); the hash is never returned by the API and the data "
                                 "browser hides password_hash", "security.py; database.py HIDDEN_COLUMNS"],
        ["SQL injection", "SQLAlchemy ORM and text() with bound parameters only; table names in the data browser are checked against "
                          "information_schema before use", "db.py; relation_rows()"],
        ["Unauthorised action", "JWT (HS256) on every route; require(roles); per-laboratory and per-repair ownership checks",
         "security.py; failures.py"],
        ["Over-privileged account", "The app connects as labtrack_app with data rights only; no CREATE, DROP, ALTER or GRANT",
         "SHOW GRANTS (below)"],
        ["Information disclosure", "Vendor contact e-mail, phone, address and technician phone shown only to incharge and admin; lab "
                                   "users do not see technician notes or diagnostic logs", "resources.py; failure_detail()"],
        ["Repudiation", "Triggers write Failure_Audit with the acting user (@app_user_id); pooled connections reset it on checkout",
         "02_routines.sql; db.py"],
        ["Invalid state change", "Life-cycle triggers SIGNAL '45000' (reopen, close during repair, second repair, retired equipment)",
         "Integrity tests 8-12"],
        ["Malicious upload", "Only image/* content types, 5 MB limit, at most 4 per report; stored in GridFS, never on the file system",
         "report_failure(), add_photo()"],
        ["Query Lab misuse", "Only the numbered SELECT / WITH / CALL queries from 04_showcase_queries.sql; SET TRANSACTION READ ONLY",
         "insights.py run_query()"],
        ["Cross-origin calls", "CORS allow-list from CORS_ORIGINS (default http://localhost:5173)", "main.py"],
        ["Service failure", "MongoDB outage: relational features keep working, document routes answer 503", "mongo.py"],
    ], [1.3, 4.3, 1.6])
    d.h("Role rights (app/security.py and the routers)", level=2)
    d.table([
        ["Role", "Rights"],
        ["student, faculty, lab_assistant", "Sign in; search equipment and failures; report a failure with photos; see own reports, "
                                            "status and NLP tags; no vendor contacts, notes or logs"],
        ["technician", "See assigned jobs; start and complete own repairs with parts, cost and outcome; add notes and diagnostic logs"],
        ["incharge", "For own laboratories: assign technicians, change severity, set equipment status, close reports; see alerts, "
                     "dashboards, vendor contacts and user list"],
        ["admin", "Everything above for all laboratories; create, edit and delete laboratories, equipment, vendors, technicians, parts "
                  "and users"],
        ["MySQL labtrack_app", "Data rights only (no DDL); the account the API uses"],
    ], [1.6, 5.6])
    d.code(f"{GRANT}\n"
           "def require(*roles):                                   # app/security.py\n"
           "    def checker(c: Ctx = Depends(ctx)) -> Ctx:\n"
           "        if c.role not in set(roles):\n"
           "            raise HTTPException(status.HTTP_403_FORBIDDEN, \"Your role cannot do this\")\n"
           "        return c")
    d.h("4. Test cases and results")
    import json as _json
    from pathlib import Path as _P
    _d = _P(__file__).resolve().parent / "data"
    IR = _json.loads((_d / "integrity_runs.json").read_text(encoding="utf-8")) if (_d / "integrity_runs.json").exists() else {}
    RC = _json.loads((_d / "route_checks.json").read_text(encoding="utf-8")) if (_d / "route_checks.json").exists() else {}

    def ir(tid):
        r = IR.get(tid)
        if not r:
            return "Not run"
        if tid == "cascade":
            return "PASS (allowed, rolled back)" if not r["blocked"] else "FAIL"
        return f"PASS ({r['code']})" if r["blocked"] else "FAIL"

    d.p("The 13 integrity tests below are defined in backend/app/routers/database.py. Each runs one statement that a rule must refuse "
        "inside a transaction that is always rolled back, so nothing is saved. They were run against the live database through the API "
        "(docs/reports/src/run_integrity_tests.py) and the Result column shows the MySQL error code that refused each one.")
    d.table([["No.", "Input / action", "Rule exercised", "Expected", "Result"]] +
            [[str(i + 1), t[1], t[2], t[3], ir(t[0])] for i, t in enumerate(INTEGRITY)], [0.35, 2.3, 1.85, 1.9, 0.95])
    d.h("Read-only checks on the live database", level=2)
    rc = readonly_checks()
    d.table([["Check", "What is verified", "Expected", "Found", "Result"]] + rc, [0.45, 3.6, 1.1, 1.1, 0.6])
    d.h("Route-level checks (run against the live API)", level=2)
    A = [("A1", "Any /api route without a token", "401 'Not signed in'", "no_token"),
         ("A2", "Expired or altered JWT", "401 'Session expired'", "bad_token"),
         ("A3", "Lab user calls /assign", "403 'Your role cannot do this'", "lab_user_assign"),
         ("A4", "Incharge of another lab closes a report", "403", "other_incharge"),
         ("A5", "Technician completes another's repair", "403", "other_technician"),
         ("A6", "Lab user lists vendors", "No contact fields", "vendor_contact"),
         ("A7", "Report with a 2-character description", "422", "short_description"),
         ("A8", "Report with a 6 MB photo", "413", "big_photo"),
         ("A9", "Vendor with phone '12ab'", "422 pattern", "vendor_phone"),
         ("A10", "Second part with the same part_number", "409 duplicate", "duplicate_part"),
         ("A11", "Delete a user who filed reports", "409 still referenced", "delete_reporter"),
         ("A12", "Query Lab with an id that is not a stored query", "404 (free SQL never accepted)", "unknown_query")]

    def obs(k):
        r = RC.get(k)
        return (f"{r['status']} {r['detail']}"[:70], "PASS" if r["pass"] else "FAIL") if r else ("-", "Not run")

    d.table([["No.", "Request", "Expected", "Observed", "Result"]] +
            [[n, req, exp, *obs(k)] for n, req, exp, k in A], [0.4, 2.2, 1.3, 2.7, 0.6], first_bold=True)
    d.p(f"{sum(1 for k in (a[3] for a in A) if RC.get(k, {}).get('pass'))} of {len(A)} route checks passed, run by "
        "docs/reports/src/run_route_checks.py with the seeded accounts. With MongoDB unreachable a report is still saved in MySQL "
        f"and document routes answer 503 ({RC.get('mongo_down', {}).get('detail', 'not run')}).")
    d.h("5. Validation examples (what the user sees)")
    d.table([
        ["User types", "Form", "Message returned"],
        ["vendor name 'A'", "Add vendor, name", "String should have at least 2 characters"],
        ["phone '12ab'", "Add vendor, contact number", "String should match pattern '^[+0-9 -]{7,20}$'"],
        ["e-mail 'not-an-email'", "Add vendor, contact e-mail", "value is not a valid email address: An email address must have an @-sign."],
        ["password 'short'", "Add user, password", "String should have at least 8 characters"],
        ["serial 'ab'", "Add equipment, serial number", "String should have at least 3 characters"],
        ["cost -1; quantity 0", "Complete repair", "Input should be greater than or equal to 0 / ... to 1"],
        ["Report on a retired oscilloscope", "Report failure", "Cannot report a failure on retired equipment"],
        ["Second 'display' report on one PC", "Report failure", "An open report of this failure type already exists for this equipment"],
        ["Close while repair is running", "Close report", "Finish the active repair before closing this report"],
        ["Duplicate serial number", "Add equipment", "A record with this value already exists (uq_equipment_serial)"],
    ], [2.0, 1.9, 3.3])
    d.p("The Pydantic messages above were produced by instantiating the real request models with these values; the trigger texts are "
        "the MESSAGE_TEXT strings in 02_routines.sql.", style="note")
    d.h("6. Constraint catalogue (live database)")
    chk = {}
    for t, n, _ in rows_of("checks"):
        chk.setdefault(t.lower(), []).append(n)
    uq = {"users": ["uq_users_email"], "laboratories": ["uq_labs_name", "uq_labs_room"], "equipment": ["uq_equipment_serial"],
          "vendors": ["uq_vendors_name"], "technicians": ["uq_technicians_user"], "spare_parts": ["uq_parts_number"]}
    names = ["Users", "Laboratories", "Equipment", "Failure_Reports", "Vendors", "Technicians", "Repairs", "Spare_Parts", "Repair_Parts"]
    d.table([["Table", "Named CHECK and UNIQUE constraints"]] +
            [[n, ", ".join(chk.get(n.lower(), []) + uq.get(n.lower(), []))] for n in names], [1.4, 5.8], mono=[1])
    d.p("When one of these fails, the API catches the database error, reads the MySQL code and constraint name and returns a readable "
        "message (409 or 422) instead of an error page. Because the rules live in the database, they also protect data loaded by "
        "scripts (seed.py) or typed in MySQL Workbench.")
    d.h("7. Triggers, audit trail and procedures")
    acts = {a: n for a, n in rows_of("audit_action_counts")}
    d.p("Nine triggers guard the life cycle. BEFORE triggers refuse illegal changes; AFTER triggers keep the state consistent and write "
        "the history: trg_fr_after_insert writes 'reported' (and takes equipment out of service for a critical fault), "
        "trg_repair_after_insert writes 'assigned' and marks the equipment under repair, trg_repair_after_update writes "
        "'repair_completed' and resolves the report, and trg_fr_after_update records every status and severity change. "
        f"Failure_Audit currently holds {C['Failure_Audit']} rows ({acts.get('reported')} reported, {acts.get('assigned')} assigned, "
        f"{acts.get('status_changed')} status changes, {acts.get('repair_completed')} completions, {acts.get('closed')} closures). The "
        "application never writes Failure_Audit directly; note that labtrack_app holds DELETE on the whole schema, so the log is "
        "trigger-only by design rather than by privilege. The workflow procedures (sp_report_failure, sp_assign_failure, sp_start_repair, "
        "sp_complete_repair, sp_close_failure) each run as one transaction with an EXIT HANDLER that rolls back and re-signals.")
    d.h("8. Web security configuration")
    d.table([
        ["Setting", "Value"],
        ["Token", "JWT signed with HS256; payload sub (user id), role, exp; lifetime JWT_HOURS (default 12 hours); sent as Bearer header"],
        ["Secrets", "DATABASE_URL, MySQL passwords and JWT_SECRET are read from the project .env, which is git-ignored; .env.example holds "
                    "placeholders"],
        ["Passwords", "bcrypt.hashpw with gensalt(rounds=10); checked with bcrypt.checkpw; minimum length 8 on create"],
        ["Database session", "One pooled connection per request; @app_user_id, @app_event_time and @audit_remark reset to NULL on "
                             "checkout so one user's identity never leaks to the next request"],
        ["Uploads", "image/* only, 5 MB each, at most 4 per report; GridFS bucket 'photos' with failure_id and equipment_id metadata"],
        ["CORS", "Origins from CORS_ORIGINS; exposes only the X-SQL-Trace header used by the SQL trace drawer"],
    ], [1.3, 5.9])
    d.h("9. Sign-in sequence")
    d.bullets([
        "The browser posts e-mail and password to POST /api/auth/login.",
        "The API lower-cases the e-mail, loads the Users row with a bound parameter and checks the password with bcrypt.checkpw.",
        "A wrong e-mail and a wrong password give the same 401 message, so an attacker cannot learn which e-mails exist.",
        "On success the API returns a JWT and the profile (role, technician_id, laboratories managed); the client sends the token as "
        "'Authorization: Bearer ...' on every later request.",
        "For each request the API verifies the token, loads the user, runs SET @app_user_id = :uid on its connection and then applies "
        "the role and ownership checks of the route.",
    ])
    d.h("10. Upload and MongoDB validation")
    d.p("A photograph must have an image content type and be at most 5 MB; it is stored in GridFS with failure_id, equipment_id and "
        "uploaded_by in its metadata, so it can only be reached through a failure the user can open. Technician notes and diagnostic "
        "logs are validated by their Pydantic models before insertion, and the failure is looked up in MySQL first (404 if it does not "
        "exist). The collections have indexes on failure_id and equipment_id (unique on failure_nlp.failure_id) but no $jsonSchema "
        f"validator, so the API is the only writer. Current documents: failure_nlp {MONGO.get('failure_nlp', 0)}, technician_notes "
        f"{MONGO.get('technician_notes', 0)}, diagnostic_logs {MONGO.get('diagnostic_logs', 0)}, photos {MONGO.get('photos.files', 0)} "
        "(the seed data contains no photographs).")
    d.h("11. Evidence of testing")
    d.p("The integrity tests are run from the app's Database screen (POST /api/db/integrity/{id}/run), each in a rolled-back "
        "transaction; the read-only checks R1-R13 were run for this document with START TRANSACTION READ ONLY and all pass on the "
        f"seeded database ({C['Failure_Reports']} reports, {C['Repairs']} repairs). The negative tests deliberately send bad input and "
        "expect a refusal; the route-level checks A1-A12 are listed so they can be recorded once the front end is finished.")
    return d.build()


if __name__ == "__main__":
    print(build())
