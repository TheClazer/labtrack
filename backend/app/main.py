"""LabTrack API (FastAPI). Run: uvicorn app.main:app --reload  (from backend/)."""
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.exc import DBAPIError, IntegrityError

import uuid
from collections import OrderedDict
from datetime import datetime, timezone

from . import config, mongo
from .db import current_trace, engine
from .routers import auth, database, equipment, failures, insights, resources

app = FastAPI(title="LabTrack API", version="1.0.0",
              description="Laboratory Equipment Failure and Repair Information System")

app.add_middleware(CORSMiddleware, allow_origins=config.CORS_ORIGINS, allow_credentials=True,
                   allow_methods=["*"], allow_headers=["*"], expose_headers=["X-SQL-Trace"])

for r in (auth.router, equipment.router, failures.router, resources.router, insights.router, database.router):
    app.include_router(r)

# ---------------------------------------------------------------- SQL trace store
_traces: OrderedDict[str, dict] = OrderedDict()


@app.middleware("http")
async def sql_trace(request: Request, call_next):
    if not request.url.path.startswith("/api/") or request.url.path.startswith("/api/trace"):
        return await call_next(request)
    trace: list = []
    token = current_trace.set(trace)
    try:
        response = await call_next(request)
    finally:
        current_trace.reset(token)
    if trace:
        tid = uuid.uuid4().hex[:12]
        doc = {"id": tid, "method": request.method, "path": request.url.path,
               "query": str(request.url.query), "status": response.status_code,
               "statements": trace, "total_ms": round(sum(s["ms"] for s in trace), 2)}
        _traces[tid] = doc
        while len(_traces) > 400:
            _traces.popitem(last=False)
        if config.SHARED_TRACES:   # serverless: other instances must be able to read it
            try:
                mongo.mdb().sql_traces.insert_one({**doc, "_id": tid, "created_at": datetime.now(timezone.utc)})
            except Exception:
                pass
        response.headers["X-SQL-Trace"] = tid
    return response


@app.get("/api/trace/{tid}")
def get_trace(tid: str):
    t = _traces.get(tid)
    if t is None and config.SHARED_TRACES:
        try:
            t = mongo.mdb().sql_traces.find_one({"_id": tid}, {"_id": 0, "created_at": 0})
        except Exception:
            t = None
    if t is None:
        return JSONResponse({"detail": "Trace expired"}, status_code=404)
    return t


# MySQL error codes -> readable API errors. Trigger SIGNALs (1644) carry our own messages.
_FRIENDLY = {
    1062: (409, "A record with this value already exists"),
    1451: (409, "This record is still referenced by other records, so it cannot be removed"),
    1452: (422, "A referenced record does not exist"),
    3819: (422, "A value breaks a data rule"),
    1048: (422, "A required value is missing"),
    1406: (422, "A value is too long"),
    1265: (422, "A value is not allowed for this field"),
}


@app.exception_handler(DBAPIError)
async def db_error(_: Request, exc: DBAPIError):
    args = getattr(exc.orig, "args", ())
    code = args[0] if args and isinstance(args[0], int) else None
    message = args[1] if len(args) > 1 else str(exc.orig)
    if code == 1644:  # SIGNAL SQLSTATE '45000' from a trigger or procedure
        return JSONResponse({"detail": message, "source": "database rule"}, status_code=409)
    if code in _FRIENDLY:
        status, text = _FRIENDLY[code]
        if code == 1062 and "for key" in message:
            text = f"{text} ({message.split('for key')[-1].strip(chr(39) + ' ')})"
        if code == 3819:
            text = f"{text}: {message.split('constraint')[-1].strip(chr(39) + ' .')}"
        return JSONResponse({"detail": text, "mysql_code": code}, status_code=status)
    if isinstance(exc, IntegrityError):
        return JSONResponse({"detail": "Data integrity rule violated", "mysql_code": code}, status_code=409)
    return JSONResponse({"detail": "Database error", "mysql_code": code}, status_code=500)


@app.on_event("startup")
def _startup():
    mongo.ensure_indexes()


@app.get("/api/health")
def health():
    with engine.connect() as conn:
        version = conn.exec_driver_sql("SELECT VERSION()").scalar()
    return {"mysql": version, "mongodb": mongo.available()}


# Serve the built React app (frontend/dist) when it exists: one process in production.
if config.FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str):
        target = config.FRONTEND_DIST / path
        if path and target.is_file():
            return FileResponse(target)
        return FileResponse(config.FRONTEND_DIST / "index.html")
