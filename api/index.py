"""Vercel serverless entry point: exposes the FastAPI app from backend/app."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts"))

from app.main import app  # noqa: E402,F401
