"""Settings are read from the project-root .env file (or real env vars in deployment)."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")


def _req(name: str, default: str | None = None) -> str:
    value = os.getenv(name, default)
    if value is None or value == "":
        raise RuntimeError(f"Missing setting {name}; copy .env.example to .env and fill it in")
    return value


_raw_url = _req("DATABASE_URL")                  # mysql+pymysql://user:pass@host:3306/labtrack
# Accept the URI exactly as hosted providers show it (e.g. Aiven: mysql://...?ssl-mode=REQUIRED).
MYSQL_SSL = os.getenv("MYSQL_SSL") == "1" or "ssl-mode=required" in _raw_url.lower()
DATABASE_URL = _raw_url.split("?", 1)[0]
if DATABASE_URL.startswith("mysql://"):
    DATABASE_URL = "mysql+pymysql://" + DATABASE_URL[len("mysql://"):]
MONGO_URI =os.getenv("MONGO_URI", "mongodb://localhost:27017")
MONGO_DB = os.getenv("MONGO_DB", "labtrack")
JWT_SECRET = _req("JWT_SECRET", "dev-only-change-me")
JWT_HOURS = int(os.getenv("JWT_HOURS", "12"))
# On serverless hosts (Vercel) each request may hit a different instance: keep SQL traces in MongoDB.
SHARED_TRACES = os.getenv("SHARED_TRACES", "1" if os.getenv("VERCEL") else "0") == "1"
CORS_ORIGINS =[o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
SHOWCASE_SQL = ROOT_DIR / "database" / "04_showcase_queries.sql"
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"
