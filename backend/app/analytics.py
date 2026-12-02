"""Reliability analytics with Pandas: MTBF, MTTR, trends, costs, watchlist.

MTBF (mean time between failures) for an item = mean gap in days between
its consecutive failure reports. MTTR (mean time to repair) = mean
downtime_days of completed repairs (completion_date - start_date).
"""
from __future__ import annotations

from datetime import date

import numpy as np
import pandas as pd
from sqlalchemy.orm import Session

from .db import rows

FAILURE_SQL = """
SELECT f.failure_id, f.equipment_id, f.reported_date, f.failure_type, f.severity, f.report_status,
       e.equipment_name, e.category, e.manufacturer, e.model_number, e.lab_id, l.lab_name,
       e.equipment_status
  FROM Failure_Reports f
  JOIN Equipment e    ON e.equipment_id = f.equipment_id
  JOIN Laboratories l ON l.lab_id = e.lab_id
 WHERE (:lab_id IS NULL OR e.lab_id = :lab_id)
   AND (:category IS NULL OR e.category = :category)
"""

REPAIR_SQL = """
SELECT repair_id, failure_id, equipment_id, lab_id, lab_name, category, manufacturer, model_number,
       technician_name, technician_type, vendor_name, start_date, completion_date, repair_outcome,
       repair_cost, parts_cost, total_cost, downtime_days
  FROM v_repair_details
 WHERE (:lab_id IS NULL OR lab_id = :lab_id)
   AND (:category IS NULL OR category = :category)
"""


def _frames(db: Session, lab_id: int | None, category: str | None):
    params = {"lab_id": lab_id, "category": category}
    f = pd.DataFrame(rows(db, FAILURE_SQL, params))
    r = pd.DataFrame(rows(db, REPAIR_SQL, params))
    if not f.empty:
        f["reported_date"] = pd.to_datetime(f["reported_date"])
    if not r.empty:
        for col in ("start_date", "completion_date"):
            r[col] = pd.to_datetime(r[col])
        for col in ("repair_cost", "parts_cost", "total_cost"):
            r[col] = r[col].astype(float)
    return f, r


def _gaps(f: pd.DataFrame) -> pd.DataFrame:
    """One row per consecutive failure pair on the same equipment, with the gap in days."""
    if f.empty:
        return pd.DataFrame(columns=["equipment_id", "gap_days"])
    g = f.sort_values(["equipment_id", "reported_date"]).copy()
    g["gap_days"] = g.groupby("equipment_id")["reported_date"].diff().dt.days
    return g.dropna(subset=["gap_days"])


def _clean(value):
    if value is None:
        return None
    if isinstance(value, (np.floating, float)):
        return None if np.isnan(value) else round(float(value), 1)
    if isinstance(value, (np.integer,)):
        return int(value)
    return value


def _records(df: pd.DataFrame) -> list[dict]:
    return [{k: _clean(v) for k, v in row.items()} for row in df.to_dict(orient="records")]


def summary(db: Session, lab_id: int | None = None, category: str | None = None, months: int = 24) -> dict:
    f, r = _frames(db, lab_id, category)
    today = pd.Timestamp(date.today())
    start = (today - pd.DateOffset(months=months - 1)).to_period("M").to_timestamp()
    month_index = pd.period_range(start, today, freq="M")

    out: dict = {"months": [str(p) for p in month_index]}

    # --- headline numbers -------------------------------------------------
    gaps = _gaps(f)
    done = r[r["completion_date"].notna()] if not r.empty else r
    last12 = today - pd.DateOffset(months=12)
    out["headline"] = {
        "failures_12m": int((f["reported_date"] >= last12).sum()) if not f.empty else 0,
        "open_failures": int(f["report_status"].isin(["reported", "assigned", "in_progress"]).sum()) if not f.empty else 0,
        "mtbf_days": _clean(gaps["gap_days"].mean()) if not gaps.empty else None,
        "mttr_days": _clean(done["downtime_days"].mean()) if not done.empty else None,
        "repair_spend_12m": round(float(r.loc[r["start_date"] >= last12, "total_cost"].sum()), 2) if not r.empty else 0.0,
        "downtime_days_12m": int(r.loc[r["start_date"] >= last12, "downtime_days"].sum()) if not r.empty else 0,
    }

    # --- monthly failure trend by type -----------------------------------
    if not f.empty:
        fm = f[f["reported_date"] >= start].copy()
        fm["month"] = fm["reported_date"].dt.to_period("M")
        pivot = (fm.pivot_table(index="month", columns="failure_type", values="failure_id",
                                aggfunc="count", fill_value=0)
                   .reindex(month_index, fill_value=0))
        top_types = pivot.sum().sort_values(ascending=False)
        out["failure_trend"] = {
            "types": [t for t in top_types.index if top_types[t] > 0],
            "series": [{"month": str(m), **{t: int(pivot.loc[m, t]) for t in pivot.columns}}
                       for m in pivot.index],
        }
        out["by_type"] = [{"failure_type": t, "count": int(c)} for t, c in top_types.items() if c > 0]
    else:
        out["failure_trend"] = {"types": [], "series": []}
        out["by_type"] = []

    # --- monthly repair cost (service vs parts) ---------------------------
    if not r.empty:
        rm = r[r["start_date"] >= start].copy()
        rm["month"] = rm["start_date"].dt.to_period("M")
        cost = rm.groupby("month")[["repair_cost", "parts_cost"]].sum().reindex(month_index, fill_value=0)
        out["cost_trend"] = [{"month": str(m), "service": round(float(row.repair_cost), 2),
                              "parts": round(float(row.parts_cost), 2)} for m, row in cost.iterrows()]
    else:
        out["cost_trend"] = []

    # --- per-lab downtime, MTTR and MTBF ----------------------------------
    if not f.empty:
        lab_fail = f.groupby(["lab_id", "lab_name"]).agg(failures=("failure_id", "count")).reset_index()
        lab_gap = gaps.groupby("lab_id")["gap_days"].mean().rename("mtbf_days")
        lab_fail = lab_fail.merge(lab_gap, on="lab_id", how="left")
        if not done.empty:
            lab_rep = done.groupby("lab_id").agg(mttr_days=("downtime_days", "mean"),
                                                 downtime_days=("downtime_days", "sum"),
                                                 cost=("total_cost", "sum")).reset_index()
            lab_fail = lab_fail.merge(lab_rep, on="lab_id", how="left")
        out["by_lab"] = _records(lab_fail.sort_values("failures", ascending=False))
    else:
        out["by_lab"] = []

    # --- reliability by model ---------------------------------------------
    if not f.empty:
        units = pd.DataFrame(rows(db, """SELECT manufacturer, model_number, category, COUNT(*) AS units
                                            FROM Equipment GROUP BY manufacturer, model_number, category"""))
        model_fail = f.groupby(["manufacturer", "model_number"]).agg(failures=("failure_id", "count")).reset_index()
        g2 = gaps.groupby(["manufacturer", "model_number"])["gap_days"].mean().rename("mtbf_days").reset_index()
        m = units.merge(model_fail, on=["manufacturer", "model_number"], how="inner").merge(
            g2, on=["manufacturer", "model_number"], how="left")
        if not done.empty:
            mt = done.groupby(["manufacturer", "model_number"])["downtime_days"].mean().rename("mttr_days").reset_index()
            m = m.merge(mt, on=["manufacturer", "model_number"], how="left")
        m["failures_per_unit"] = (m["failures"] / m["units"]).round(2)
        out["by_model"] = _records(m.sort_values("failures_per_unit", ascending=False).head(12))
    else:
        out["by_model"] = []

    # --- technician type comparison ---------------------------------------
    if not done.empty:
        tt = done.groupby("technician_type").agg(jobs=("repair_id", "count"),
                                                 mttr_days=("downtime_days", "mean"),
                                                 avg_cost=("total_cost", "mean")).reset_index()
        out["by_technician_type"] = _records(tt)
    else:
        out["by_technician_type"] = []

    out["watchlist"] = watchlist(f, r)
    return out


def watchlist(f: pd.DataFrame, r: pd.DataFrame) -> list[dict]:
    """Equipment that is failing more often over time: preventive-maintenance
    or replacement candidates (the synopsis' innovative experiment)."""
    if f.empty:
        return []
    active = f[f["equipment_status"] != "retired"]
    gaps = _gaps(active)
    out = []
    for eq_id, g in gaps.groupby("equipment_id"):
        if len(g) < 2:
            continue
        seq = g["gap_days"].to_numpy(dtype=float)
        latest, earlier = seq[-1], seq[:-1].mean()
        slope = float(np.polyfit(np.arange(len(seq)), seq, 1)[0]) if len(seq) >= 3 else latest - earlier
        failures = int((f["equipment_id"] == eq_id).sum())
        unrepairable = 0
        cost = 0.0
        if not r.empty:
            er = r[r["equipment_id"] == eq_id]
            unrepairable = int((er["repair_outcome"] == "not_repairable").sum())
            cost = float(er["total_cost"].sum())
        accelerating = latest < 0.6 * earlier and slope < 0
        if accelerating or failures >= 5 or unrepairable:
            row = g.iloc[-1]
            reasons = []
            if accelerating:
                reasons.append(f"gap between failures fell from ~{earlier:.0f} to {latest:.0f} days")
            if failures >= 5:
                reasons.append(f"{failures} failures on record")
            if unrepairable:
                reasons.append("declared not repairable before")
            out.append({
                "equipment_id": int(eq_id),
                "equipment_name": row["equipment_name"],
                "model_number": row["model_number"],
                "lab_name": row["lab_name"],
                "failures": failures,
                "mtbf_days": round(float(seq.mean()), 1),
                "latest_gap_days": int(latest),
                "repair_spend": round(cost, 2),
                "recommendation": "replace" if (failures >= 6 or unrepairable or cost > 20000) else "preventive maintenance",
                "reasons": reasons,
            })
    out.sort(key=lambda d: (d["recommendation"] != "replace", d["latest_gap_days"]))
    return out[:15]


def equipment_reliability(db: Session, equipment_id: int) -> dict:
    f = pd.DataFrame(rows(db, "SELECT reported_date FROM Failure_Reports WHERE equipment_id = :e ORDER BY reported_date",
                          {"e": equipment_id}))
    r = pd.DataFrame(rows(db, """SELECT downtime_days, total_cost FROM v_repair_details
                                  WHERE equipment_id = :e AND completion_date IS NOT NULL""", {"e": equipment_id}))
    mtbf = None
    if len(f) >= 2:
        mtbf = _clean(pd.to_datetime(f["reported_date"]).diff().dt.days.mean())
    return {
        "failures": int(len(f)),
        "mtbf_days": mtbf,
        "mttr_days": _clean(r["downtime_days"].mean()) if not r.empty else None,
        "total_downtime_days": int(r["downtime_days"].sum()) if not r.empty else 0,
        "total_cost": round(float(r["total_cost"].astype(float).sum()), 2) if not r.empty else 0.0,
    }
