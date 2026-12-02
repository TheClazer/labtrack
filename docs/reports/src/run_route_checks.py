"""Run the route-level checks listed in the reports against the running API and
save the observed results to data/route_checks.json.

    docs\\.venv\\Scripts\\python.exe docs\\reports\\src\\run_route_checks.py

Needs the API on :8000 (run.bat). Uses seeded accounts. Every check is one that the
API must refuse, except F11, which reports a fault while MongoDB is unreachable
(a second API process is started for it with a dead MONGO_URI).
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import pymysql

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
API = "http://127.0.0.1:8000"
PW = "LabTrack@2026"
sys.path.insert(0, str(ROOT / "scripts"))
from dotenv import load_dotenv  # noqa: E402

load_dotenv(ROOT / ".env")
from setup_db import app_url  # noqa: E402


def call(method, path, token=None, body=None, form=None, files=None, base=API):
    headers, data = {}, None
    if token:
        headers["Authorization"] = f"Bearer {token}"
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json"
    if form is not None:
        b = uuid.uuid4().hex
        parts = [f'--{b}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode() for k, v in form.items()]
        for name, (fname, ctype, blob) in (files or {}).items():
            parts.append(f'--{b}\r\nContent-Disposition: form-data; name="{name}"; filename="{fname}"\r\n'
                         f"Content-Type: {ctype}\r\n\r\n".encode() + blob + b"\r\n")
        data = b"".join(parts) + f"--{b}--\r\n".encode()
        headers["Content-Type"] = f"multipart/form-data; boundary={b}"
    req = urllib.request.Request(base + path, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status, json.loads(r.read() or b"null")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"null")
        except ValueError:
            return e.code, None


def login(email):
    return call("POST", "/api/auth/login", body={"email": email, "password": PW})[1]["token"]


def detail(res):
    d = res[1]
    if isinstance(d, dict) and "detail" in d:
        v = d["detail"]
        return v if isinstance(v, str) else (v[0].get("msg") if isinstance(v, list) and v else str(v))
    return ""


cfg = app_url()
db = pymysql.connect(host=cfg["host"], port=cfg["port"], user=cfg["user"], password=cfg["password"],
                     database=cfg["database"], cursorclass=pymysql.cursors.DictCursor)
q = lambda sql, *a: (db.cursor().execute(sql, a), )  # noqa: E731
with db.cursor() as c:
    c.execute("SELECT email FROM Users WHERE role='student' LIMIT 1"); student = c.fetchone()["email"]
    c.execute("""SELECT f.failure_id, l.lab_id, u.email AS incharge FROM Failure_Reports f
                   JOIN Equipment e ON e.equipment_id=f.equipment_id JOIN Laboratories l ON l.lab_id=e.lab_id
                   JOIN Users u ON u.user_id=l.incharge_id WHERE f.report_status IN ('reported','resolved') LIMIT 1""")
    target = c.fetchone()
    c.execute("SELECT u.email FROM Users u JOIN Laboratories l ON l.incharge_id=u.user_id WHERE l.lab_id<>%s LIMIT 1",
              (target["lab_id"],)); other_incharge = c.fetchone()["email"]
    c.execute("""SELECT r.repair_id, r.technician_id FROM Repairs r WHERE r.completion_date IS NULL LIMIT 1"""); active = c.fetchone()
    c.execute("""SELECT u.email FROM Technicians t JOIN Users u ON u.user_id=t.user_id
                  WHERE t.technician_id<>%s LIMIT 1""", (active["technician_id"],)); other_tech = c.fetchone()["email"]
    c.execute("SELECT part_number FROM Spare_Parts LIMIT 1"); part_no = c.fetchone()["part_number"]
    c.execute("SELECT reported_by FROM Failure_Reports LIMIT 1"); reporter = c.fetchone()["reported_by"]
    c.execute("""SELECT e.equipment_id FROM Equipment e WHERE e.equipment_status='working' AND NOT EXISTS
                 (SELECT 1 FROM Failure_Reports f WHERE f.equipment_id=e.equipment_id
                   AND f.report_status IN ('reported','assigned','in_progress')) ORDER BY e.equipment_id DESC LIMIT 1""")
    free_eq = c.fetchone()["equipment_id"]

admin, stud = login("admin@labtrack.test"), login(student)
inch_other, tech_other = login(other_incharge), login(other_tech)
results = {}


def record(key, res, expect_status, note=""):
    ok = res[0] == expect_status
    results[key] = {"status": res[0], "detail": detail(res), "expected": expect_status, "pass": ok, "note": note}
    print(f"{'PASS' if ok else 'FAIL'} {key}: {res[0]} {detail(res)} {note}")


record("no_token", call("GET", "/api/equipment"), 401)
bad = admin[:-4] + ("AAAA" if not admin.endswith("AAAA") else "BBBB")
record("bad_token", call("GET", "/api/equipment", token=bad), 401)
record("lab_user_assign", call("POST", f"/api/failures/{target['failure_id']}/assign", stud, body={"technician_id": 1}), 403)
record("other_incharge", call("POST", f"/api/failures/{target['failure_id']}/close", inch_other, body={"remarks": "x"}), 403)
record("other_technician", call("POST", f"/api/repairs/{active['repair_id']}/complete", tech_other,
                                body={"repair_outcome": "repaired", "action_taken": "test only", "repair_cost": 0}), 403)
vend = call("GET", "/api/vendors", stud)
results["vendor_contact"] = {"status": vend[0], "detail": "fields: " + ", ".join(sorted(vend[1][0].keys())),
                             "expected": "no contact fields", "pass": "contact_email" not in vend[1][0], "note": ""}
print("vendor_contact", results["vendor_contact"])
record("short_description", call("POST", "/api/failures", stud, form={"equipment_id": free_eq, "description": "ok",
                                                                       "severity": "low", "failure_type": "auto"}), 422)
big = b"\xff\xd8\xff" + os.urandom(6 * 1024 * 1024)
record("big_photo", call("POST", "/api/failures", stud, form={"equipment_id": free_eq, "severity": "low", "failure_type": "auto",
                                                               "description": "Route check: oversized photo upload"},
                         files={"photos": ("big.jpg", "image/jpeg", big)}), 413)
record("vendor_phone", call("POST", "/api/vendors", admin, body={"vendor_name": "Route check vendor", "contact_email": "service@vendor-check.in",
                                                                 "contact_number": "12ab"}), 422)
record("duplicate_part", call("POST", "/api/parts", admin, body={"part_name": "Duplicate", "part_number": part_no, "unit_cost": 1}), 409)
record("delete_reporter", call("DELETE", f"/api/users/{reporter}", admin), 409)
record("unknown_query", call("POST", "/api/query-lab/999/run", admin), 404,
       "only the 20 stored queries can run; free SQL is never accepted")
record("sql_in_email", call("POST", "/api/auth/login", body={"email": "' OR 1=1 -- ", "password": "x"}), 401)

# F11 / S6: report while MongoDB is unreachable (separate API process, dead MONGO_URI)
env = dict(os.environ, MONGO_URI="mongodb://127.0.0.1:1", PYTHONPATH=str(ROOT / "backend"))
proc = subprocess.Popen([str(ROOT / "backend/.venv/Scripts/python.exe"), "-m", "uvicorn", "app.main:app", "--port", "8009"],
                        cwd=ROOT / "backend", env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    for _ in range(40):
        try:
            if call("GET", "/api/health", base="http://127.0.0.1:8009")[0] == 200:
                break
        except Exception:
            pass
        time.sleep(0.5)
    health = call("GET", "/api/health", base="http://127.0.0.1:8009")
    rep = call("POST", "/api/failures", stud, base="http://127.0.0.1:8009",
               form={"equipment_id": free_eq, "severity": "low", "failure_type": "auto",
                     "description": "Route check: reported while MongoDB was unreachable"})
    notes = call("POST", f"/api/failures/{rep[1]['failure_id']}/notes", admin, body={"text": "check"},
                 base="http://127.0.0.1:8009") if rep[0] == 201 else (0, None)
    results["mongo_down"] = {"status": rep[0], "detail": f"mongodb={health[1]['mongodb']}; photos_stored={rep[1].get('photos_stored')}; "
                                                         f"add note -> {notes[0]}",
                             "expected": "201, then 503 for documents", "pass": rep[0] == 201 and notes[0] == 503,
                             "note": f"failure #{rep[1].get('failure_id')} saved in MySQL"}
    print("mongo_down", results["mongo_down"])
finally:
    proc.terminate()

out = HERE / "data" / "route_checks.json"
out.write_text(json.dumps(results, indent=1), encoding="utf-8")
print("passed", sum(r["pass"] for r in results.values()), "of", len(results), "->", out)
