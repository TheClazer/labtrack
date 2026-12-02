"""Create the LabTrack MySQL database, application user and all schema objects.

Usage (from the project root, with the backend venv's python):
    python scripts/setup_db.py            create if missing (safe to re-run)
    python scripts/setup_db.py --reset    drop and rebuild everything (data is lost)
    python scripts/setup_db.py --check    exit 0 if the schema is already installed

Locally it connects as root (MYSQL_ROOT_PASSWORD in .env) so it can create the
database and the least-privilege app user. For a hosted database leave
MYSQL_ROOT_PASSWORD empty: it then uses DATABASE_URL's account as-is.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path
from urllib.parse import unquote, urlparse

import pymysql
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
from sqlfile import load  # noqa: E402

load_dotenv(os.getenv("LABTRACK_ENV_FILE") or ROOT / ".env", override=True)   # LABTRACK_ENV_FILE=.env.deploy targets the cloud DBs
SQL_FILES = ["01_schema.sql", "02_routines.sql", "03_views.sql"]


if "ssl-mode=required" in os.environ.get("DATABASE_URL", "").lower():   # Aiven-style URI
    os.environ["MYSQL_SSL"] = "1"


def app_url():
    u = urlparse(os.environ["DATABASE_URL"].split("?", 1)[0].replace("mysql+pymysql://", "mysql://"))
    return {"host": u.hostname or "127.0.0.1", "port": u.port or 3306, "user": unquote(u.username or ""),
            "password": unquote(u.password or ""), "database": (u.path or "/labtrack").lstrip("/")}


def connect(admin: bool, database: str | None):
    cfg = app_url()
    if admin:
        return pymysql.connect(host=os.getenv("MYSQL_HOST", cfg["host"]), port=int(os.getenv("MYSQL_PORT", cfg["port"])),
                               user="root", password=os.environ["MYSQL_ROOT_PASSWORD"], database=database,
                               charset="utf8mb4", autocommit=True)
    return pymysql.connect(host=cfg["host"], port=cfg["port"], user=cfg["user"], password=cfg["password"],
                           database=database, charset="utf8mb4", autocommit=True,
                           ssl={"ssl": {}} if os.getenv("MYSQL_SSL") == "1" else None)


def installed(conn, db: str) -> bool:
    with conn.cursor() as cur:
        cur.execute("""SELECT COUNT(*) FROM information_schema.tables
                        WHERE table_schema = %s AND table_name IN ('Users','Failure_Audit')""", (db,))
        return cur.fetchone()[0] == 2


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true")
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    cfg = app_url()
    db = cfg["database"]
    admin = bool(os.getenv("MYSQL_ROOT_PASSWORD"))

    try:
        conn = connect(admin, None)
    except pymysql.err.OperationalError as e:
        print(f"Cannot reach MySQL: {e.args[1] if len(e.args) > 1 else e}")
        return 2

    with conn.cursor() as cur:
        if args.check:
            cur.execute("SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name = %s", (db,))
            return 0 if cur.fetchone()[0] and installed(conn, db) else 1

        if admin:
            if args.reset:
                cur.execute(f"DROP DATABASE IF EXISTS `{db}`")
            cur.execute(f"CREATE DATABASE IF NOT EXISTS `{db}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci")
            cur.execute("CREATE USER IF NOT EXISTS %s@'localhost' IDENTIFIED BY %s", (cfg["user"], cfg["password"]))
            cur.execute("CREATE USER IF NOT EXISTS %s@'127.0.0.1' IDENTIFIED BY %s", (cfg["user"], cfg["password"]))
            for host in ("localhost", "127.0.0.1"):
                cur.execute("ALTER USER %s@%s IDENTIFIED BY %s", (cfg["user"], host, cfg["password"]))
                # least privilege: data access + run procedures; no DDL
                cur.execute(f"GRANT SELECT, INSERT, UPDATE, DELETE, EXECUTE, CREATE TEMPORARY TABLES "
                            f"ON `{db}`.* TO %s@%s", (cfg["user"], host))
        cur.execute(f"USE `{db}`")

        if installed(conn, db) and not args.reset:
            print(f"Schema already installed in '{db}'. Use --reset to rebuild.")
            return 0

        for name in SQL_FILES:
            statements = load(ROOT / "database" / name)
            for stmt in statements:
                try:
                    cur.execute(stmt)
                except pymysql.MySQLError as e:
                    print(f"\n{name}: failed on statement:\n{stmt[:400]}\n-> {e}")
                    return 1
            print(f"  {name}: {len(statements)} statements")
    print(f"Database '{db}' is ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
