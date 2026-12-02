"""End-to-end check of the fault workflow through the HTTP API, across roles.

    python scripts/smoke_test.py            (API must be running on :8000)

Report (student) -> assign (lab incharge) -> start, note, complete with parts
(technician) -> close (incharge), then verifies statuses, the audit trail written
by triggers, the MongoDB documents and role restrictions.
"""
import json
import sys
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import pymysql
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).parent))
from setup_db import app_url  # noqa: E402

load_dotenv(Path(__file__).resolve().parents[1] / ".env")
BASE = "http://127.0.0.1:8000"
PASSWORD = "LabTrack@2026"


def call(method, path, token=None, body=None, form=None):
    headers = {}
    data = None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data = json.dumps(body).encode()
        headers["Content-Type"] = "application/json"
    if form is not None:
        boundary = uuid.uuid4().hex
        parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k, v in form.items()]
        data = ("".join(parts) + f"--{boundary}--\r\n").encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={boundary}"
    req = urllib.request.Request(BASE + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"null")


def login(email):
    status, res = call("POST", "/api/auth/login", body={"email": email, "password": PASSWORD})
    assert status == 200, (email, res)
    return res["token"]


def check(cond, label):
    print(("  ok    " if cond else "  FAIL  ") + label)
    if not cond:
        check.failed += 1


check.failed = 0


def main():
    cfg = app_url()
    conn = pymysql.connect(host=cfg["host"], port=cfg["port"], user=cfg["user"], password=cfg["password"],
                           database=cfg["database"], cursorclass=pymysql.cursors.DictCursor)
    with conn.cursor() as cur:
        cur.execute("""SELECT e.equipment_id, l.lab_id, ui.email AS incharge FROM Equipment e
                         JOIN Laboratories l ON l.lab_id = e.lab_id JOIN Users ui ON ui.user_id = l.incharge_id
                        WHERE e.equipment_status = 'working' AND e.category = 'Desktop Computer'
                          AND NOT EXISTS (SELECT 1 FROM Failure_Reports f WHERE f.equipment_id = e.equipment_id
                                            AND f.report_status IN ('reported','assigned','in_progress'))
                        LIMIT 1""")
        eq = cur.fetchone()
        cur.execute("""SELECT t.technician_id, u.email FROM Technicians t JOIN Users u ON u.user_id = t.user_id
                        WHERE t.technician_type = 'internal' LIMIT 1""")
        tech = cur.fetchone()
        cur.execute("SELECT email FROM Users WHERE role = 'student' LIMIT 1")
        student = cur.fetchone()["email"]
        cur.execute("SELECT u.email FROM Users u JOIN Laboratories l ON l.incharge_id = u.user_id WHERE l.lab_id <> %s LIMIT 1",
                    (eq["lab_id"],))
        other_incharge = cur.fetchone()["email"]
    conn.close()

    s, i, t, o = login(student), login(eq["incharge"]), login(tech["email"]), login(other_incharge)
    print(f"Equipment #{eq['equipment_id']}, technician #{tech['technician_id']}")

    st, r = call("POST", "/api/failures", s, form={
        "equipment_id": eq["equipment_id"], "severity": "high", "failure_type": "auto",
        "description": "Monitor keeps flickering and the CPU fan makes a grinding noise, then the system shuts down"})
    check(st == 201, f"student reports a fault (#{r.get('failure_id')}, NLP type {r.get('failure_type')})")
    fid = r["failure_id"]

    st, _ = call("POST", "/api/failures", s, form={"equipment_id": eq["equipment_id"], "severity": "low",
                                                   "failure_type": r["failure_type"], "description": "Same thing again today"})
    check(st == 409, "duplicate open report of the same type is refused by trigger")

    st, _ = call("POST", f"/api/failures/{fid}/assign", t, body={"technician_id": tech["technician_id"]})
    check(st == 403, "technician cannot assign")
    st, _ = call("POST", f"/api/failures/{fid}/assign", o, body={"technician_id": tech["technician_id"]})
    check(st == 403, "incharge of another lab cannot assign")
    st, a = call("POST", f"/api/failures/{fid}/assign", i, body={"technician_id": tech["technician_id"]})
    check(st == 200, f"lab incharge assigns (repair #{a.get('repair_id')})")
    rid = a["repair_id"]

    st, _ = call("POST", f"/api/failures/{fid}/close", i, body={"remarks": "too early"})
    check(st == 409, "closing during an active repair is refused by trigger")

    check(call("POST", f"/api/repairs/{rid}/start", t)[0] == 200, "technician starts work")
    check(call("POST", f"/api/failures/{fid}/notes", t, body={"text": "Fan bearing worn, thermal paste dried out."})[0] == 201,
          "technician adds a note (MongoDB)")
    st, _ = call("POST", f"/api/repairs/{rid}/complete", t, body={
        "repair_outcome": "replaced", "action_taken": "Replaced the CPU fan and reapplied thermal paste",
        "repair_cost": 200, "parts": [{"part_id": 8, "quantity_used": 1}, {"part_id": 9, "quantity_used": 1}]})
    check(st == 200, "technician completes the repair with two parts")
    check(call("POST", f"/api/failures/{fid}/close", i, body={"remarks": "Checked, working"})[0] == 200, "incharge closes the report")

    st, d = call("GET", f"/api/failures/{fid}", i)
    f = d["failure"]
    check(f["report_status"] == "closed", "report is closed")
    check(f["equipment_status"] == "working", "trigger returned the equipment to working")
    actions = [x["action"] for x in d["audit"]]
    check(actions[:2] == ["reported", "assigned"] and "repair_completed" in actions and actions[-1] == "closed",
          "audit trail: " + ", ".join(actions))
    check(len(d["repairs"][0]["parts"]) == 2 and float(d["repairs"][0]["total_cost"]) > 200, f"total cost {d['repairs'][0]['total_cost']}")
    check(d["documents"]["nlp"] is not None and len(d["documents"]["notes"]) >= 2, "NLP tags and notes stored in MongoDB")

    st, vendors = call("GET", "/api/vendors", s)
    check("contact_email" not in vendors[0], "vendor contact hidden from a student")
    st, vendors = call("GET", "/api/vendors", i)
    check("contact_email" in vendors[0], "vendor contact visible to an incharge")
    check(call("POST", "/api/labs", i, body={"lab_name": "X", "department": "XX", "building": "X", "room_number": "1"})[0] == 403,
          "incharge cannot create laboratories")

    print("\nAll checks passed." if not check.failed else f"\n{check.failed} check(s) failed.")
    return 1 if check.failed else 0


if __name__ == "__main__":
    sys.exit(main())
