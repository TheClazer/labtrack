"""Run the 13 integrity tests through the API (each in a rolled-back transaction)
and save MySQL's answers to data/integrity_runs.json for the reports.

    backend\\.venv\\Scripts\\python.exe docs\\reports\\src\\run_integrity_tests.py
"""
import json
import urllib.request
from pathlib import Path

API = "http://127.0.0.1:8000"


def call(method, path, token=None, body=None):
    req = urllib.request.Request(API + path, data=json.dumps(body).encode() if body else None, method=method,
                                 headers={"Content-Type": "application/json",
                                          **({"Authorization": f"Bearer {token}"} if token else {})})
    with urllib.request.urlopen(req) as r:
        return json.loads(r.read())


token = call("POST", "/api/auth/login", body={"email": "admin@labtrack.test", "password": "LabTrack@2026"})["token"]
out = {}
for t in call("GET", "/api/db/integrity", token):
    r = call("POST", f"/api/db/integrity/{t['id']}/run", token)
    out[t["id"]] = {"blocked": r.get("blocked"), "code": r.get("mysql_code"), "message": r.get("message"),
                    "cascade": r.get("cascade"), "rolled_back": r.get("rolled_back")}
path = Path(__file__).resolve().parent / "data" / "integrity_runs.json"
path.write_text(json.dumps(out, indent=1), encoding="utf-8")
print(sum(1 for v in out.values() if v["blocked"]), "refused of", len(out), [(k, v["code"]) for k, v in out.items()])
