"""MySQL access through SQLAlchemy.

The ORM (models.py) is used for plain CRUD. Workflow actions call stored
procedures, and reports read views, always through text() with bound
parameters, so no user input is ever concatenated into SQL.
"""
import contextvars
import os
import time
from typing import Any, Iterator

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

from . import config

engine = create_engine(
    config.DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=1800,
    pool_size=2 if os.getenv("VERCEL") else 10,   # serverless instances keep few connections
    connect_args={"charset": "utf8mb4", **({"ssl": {"ssl": {}}} if config.MYSQL_SSL else {})},
)


@event.listens_for(engine, "checkout")
def _reset_session_vars(dbapi_conn, *_):
    # Pooled connections are reused: never leak one user's identity to the next request.
    with dbapi_conn.cursor() as cur:
        cur.execute("SET @app_user_id = NULL, @app_event_time = NULL, @audit_remark = NULL")


SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


# ---------------------------------------------------------------- SQL trace
# Every statement a request runs is recorded (with timing and row count) so
# the UI can show the exact SQL behind each screen.
current_trace: contextvars.ContextVar[list | None] = contextvars.ContextVar("sql_trace", default=None)
_HIDDEN = ("SET @app_user_id = NULL", "SELECT @@", "SHOW ", "ROLLBACK", "COMMIT")


@event.listens_for(engine, "before_cursor_execute")
def _before(conn, cursor, statement, parameters, context, executemany):
    conn.info.setdefault("trace_t0", []).append(time.perf_counter())


@event.listens_for(engine, "after_cursor_execute")
def _after(conn, cursor, statement, parameters, context, executemany):
    started = conn.info["trace_t0"].pop()
    trace = current_trace.get()
    if trace is None or statement.lstrip().startswith(_HIDDEN):
        return
    executed = getattr(cursor, "_executed", None) or statement
    if isinstance(executed, bytes):
        executed = executed.decode("utf-8", "replace")
    trace.append({
        "sql": executed.strip(),
        "ms": round((time.perf_counter() - started) * 1000, 2),
        "rows": cursor.rowcount if cursor.rowcount is not None and cursor.rowcount >= 0 else None,
    })


def open_session() -> tuple[Session, Any]:
    """A session pinned to ONE pooled connection for the whole request, so the
    @app_user_id session variable survives commits inside the request."""
    conn = engine.connect()
    return Session(bind=conn, autoflush=False, expire_on_commit=False), conn


def get_db() -> Iterator[Session]:
    db, conn = open_session()
    try:
        yield db
    finally:
        db.close()
        conn.close()


def act_as(db: Session, user_id: int) -> None:
    """Tell the audit triggers who is acting on this connection."""
    db.execute(text("SET @app_user_id = :uid"), {"uid": user_id})


def rows(db: Session, sql: str, params: dict[str, Any] | None = None) -> list[dict]:
    result = db.execute(text(sql), params or {})
    return [dict(r._mapping) for r in result]


def one(db: Session, sql: str, params: dict[str, Any] | None = None) -> dict | None:
    found = rows(db, sql, params)
    return found[0] if found else None


def call_proc(db: Session, name: str, args: list[Any], out: str | None = None) -> Any:
    """CALL a stored procedure with bound IN args and an optional OUT variable."""
    placeholders = ", ".join(f":a{i}" for i in range(len(args)))
    params = {f"a{i}": v for i, v in enumerate(args)}
    if out:
        placeholders = f"{placeholders}, @{out}" if placeholders else f"@{out}"
    db.execute(text(f"CALL {name}({placeholders})"), params)
    value = db.execute(text(f"SELECT @{out}")).scalar() if out else None
    db.commit()
    return value


def call_proc_rows(db: Session, name: str, args: list[Any]) -> list[dict]:
    placeholders = ", ".join(f":a{i}" for i in range(len(args)))
    params = {f"a{i}": v for i, v in enumerate(args)}
    result = db.execute(text(f"CALL {name}({placeholders})"), params)
    data = [dict(r._mapping) for r in result]
    result.close()
    return data
