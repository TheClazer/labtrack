"""Dashboards, alerts and the SQL showcase ("query lab")."""
import re
import time
from functools import lru_cache

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text

from .. import analytics, config, mongo
from ..db import call_proc_rows, rows
from ..security import Ctx, ctx, require

router = APIRouter(prefix="/api", tags=["insights"])


@router.get("/analytics/summary")
def summary(c: Ctx = Depends(ctx), lab_id: int | None = None, category: str | None = None,
            months: int = Query(24, ge=3, le=60)):
    data = analytics.summary(c.db, lab_id, category, months)
    data["lab_health"] = rows(c.db, "SELECT * FROM v_lab_health ORDER BY health_pct")
    data["parts"] = rows(c.db, """SELECT part_name, part_number, quantity_used, total_cost
                                    FROM v_part_consumption WHERE quantity_used > 0
                                   ORDER BY total_cost DESC LIMIT 10""")
    if mongo.available():
        pipeline = [{"$unwind": "$components"},
                    {"$group": {"_id": "$components", "count": {"$sum": 1}}},
                    {"$sort": {"count": -1}}, {"$limit": 10}]
        data["top_components"] = [{"component": d["_id"], "count": d["count"]}
                                  for d in mongo.mdb().failure_nlp.aggregate(pipeline)]
    else:
        data["top_components"] = []
    return data


@router.get("/alerts")
def alerts(c: Ctx = Depends(ctx)):
    return {
        "warranty": rows(c.db, "SELECT * FROM v_warranty_alerts ORDER BY days_left"),
        "repeat": rows(c.db, "SELECT * FROM v_repeat_failure_alerts ORDER BY failures_365d DESC, last_failure DESC"),
        "stale": rows(c.db, """SELECT failure_id, equipment_name, lab_name, severity, report_status, reported_date,
                                      DATEDIFF(CURDATE(), reported_date) AS age_days
                                 FROM v_open_failures
                                WHERE (report_status = 'reported' AND reported_date <= CURDATE() - INTERVAL 3 DAY)
                                   OR (severity IN ('high','critical') AND reported_date <= CURDATE() - INTERVAL 7 DAY)
                                ORDER BY age_days DESC LIMIT 20"""),
    }


@router.get("/technicians/{technician_id}/jobs")
def technician_jobs(technician_id: int, c: Ctx = Depends(ctx)):
    return rows(c.db, """SELECT * FROM v_repair_details WHERE technician_id = :t
                          ORDER BY completion_date IS NOT NULL, start_date DESC LIMIT 100""", {"t": technician_id})


# ------------------------------------------------------------- query lab
_HEADER = re.compile(r"^--\s*Q(\d+)\s*[:.]\s*(.+)$")


@lru_cache(maxsize=1)
def _showcase() -> list[dict]:
    """Parse database/04_showcase_queries.sql into numbered, titled queries."""
    queries, current = [], None
    for line in config.SHOWCASE_SQL.read_text(encoding="utf-8").splitlines():
        m = _HEADER.match(line.strip())
        if m:
            current = {"id": int(m.group(1)), "title": m.group(2).strip(), "topic": "", "sql": []}
            queries.append(current)
        elif current is not None:
            if line.strip().startswith("-- topic:"):
                current["topic"] = line.split(":", 1)[1].strip()
            elif not (line.strip().startswith("--") and not current["sql"]):
                current["sql"].append(line)
    for q in queries:
        q["sql"] = "\n".join(q["sql"]).strip().rstrip(";").strip()
    return [q for q in queries if q["sql"]]


@router.get("/query-lab")
def list_queries(c: Ctx = Depends(ctx)):
    return [{k: q[k] for k in ("id", "title", "topic", "sql")} for q in _showcase()]


@router.post("/query-lab/{qid}/run")
def run_query(qid: int, c: Ctx = Depends(ctx)):
    q = next((q for q in _showcase() if q["id"] == qid), None)
    if q is None:
        raise HTTPException(404, "No such query")
    first = q["sql"].lstrip().split(None, 1)[0].upper()
    if first not in ("SELECT", "WITH", "CALL"):
        raise HTTPException(400, "Only read queries are runnable here")
    started = time.perf_counter()
    if first == "CALL":
        m = re.match(r"CALL\s+(\w+)\s*\((.*)\)", q["sql"], re.S | re.I)
        args = [a.strip() for a in m.group(2).split(",") if a.strip()] if m else []
        data = call_proc_rows(c.db, m.group(1), [int(a) for a in args])
    else:
        c.db.commit()                                   # SET TRANSACTION needs no open transaction
        c.db.execute(text("SET TRANSACTION READ ONLY"))  # applies to the next transaction only
        result = c.db.execute(text(q["sql"]))
        data = [dict(r._mapping) for r in result.fetchmany(500)]
        c.db.rollback()
    ms = round((time.perf_counter() - started) * 1000, 1)
    columns = list(data[0].keys()) if data else []
    return {"id": qid, "columns": columns, "rows": data, "row_count": len(data), "elapsed_ms": ms}
