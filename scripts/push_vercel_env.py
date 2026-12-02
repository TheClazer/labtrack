"""Copy the deployment settings from .env.deploy into the linked Vercel project
(production), without printing any value.

    backend\\.venv\\Scripts\\python.exe scripts\\push_vercel_env.py
"""
import subprocess
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[1]
vals = dotenv_values(ROOT / ".env.deploy")
keys = ["DATABASE_URL", "MONGO_URI", "MONGO_DB", "JWT_SECRET"]
npx = "npx.cmd" if sys.platform == "win32" else "npx"
for k in keys:
    v = (vals.get(k) or "").strip()
    if not v:
        print(f"{k}: missing in .env.deploy, skipped")
        continue
    subprocess.run([npx, "--yes", "vercel@latest", "env", "rm", k, "production", "--yes"], cwd=ROOT,
                   capture_output=True, text=True)
    r = subprocess.run([npx, "--yes", "vercel@latest", "env", "add", k, "production"], cwd=ROOT,
                       input=v, capture_output=True, text=True)
    print(f"{k}: {'added' if r.returncode == 0 else 'FAILED: ' + (r.stderr or r.stdout).strip().splitlines()[-1]}")
