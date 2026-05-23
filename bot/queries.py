"""
bot/queries.py
Period-filtered data queries for the Telegram bot.
Wraps api/data_loader and adds current vs previous period comparison.
"""

import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from api import data_loader as dl

# ── Period definitions ────────────────────────────────────────────────────────
PERIODS = {
    "7d":   {"label": "Last 7 days",   "days": 7},
    "30d":  {"label": "Last 30 days",  "days": 30},
    "90d":  {"label": "Last 3 months", "days": 90},
    "180d": {"label": "Last 6 months", "days": 180},
    "ytd":  {"label": "Year to date",  "ytd": True},
    "2024": {"label": "2024",          "year": 2024},
    "2023": {"label": "2023",          "year": 2023},
    "2022": {"label": "2022",          "year": 2022},
}

REF_DATE = pd.Timestamp("2024-12-31")   # last date in dataset


def _date_window(period_key: str):
    """Returns (start_cur, end_cur, start_prev, end_prev) as Timestamps."""
    p = PERIODS[period_key]
    end = REF_DATE

    if "year" in p:
        y = p["year"]
        start_cur  = pd.Timestamp(f"{y}-01-01")
        end_cur    = pd.Timestamp(f"{y}-12-31")
        start_prev = pd.Timestamp(f"{y-1}-01-01")
        end_prev   = pd.Timestamp(f"{y-1}-12-31")
    elif p.get("ytd"):
        start_cur  = pd.Timestamp(f"{end.year}-01-01")
        end_cur    = end
        days       = (end_cur - start_cur).days
        start_prev = start_cur - timedelta(days=days)
        end_prev   = start_cur - timedelta(days=1)
    else:
        days       = p["days"]
        start_cur  = end - timedelta(days=days)
        end_cur    = end
        start_prev = start_cur - timedelta(days=days)
        end_prev   = start_cur - timedelta(days=1)

    return start_cur, end_cur, start_prev, end_prev


def _filter(df: pd.DataFrame, start, end) -> pd.DataFrame:
    return df[(df["Date"] >= start) & (df["Date"] <= end)]


def _delta(cur_val, prev_val, pct=True):
    """Return formatted delta string with arrow."""
    if prev_val == 0 or pd.isna(prev_val):
        return ""
    diff = cur_val - prev_val
    sign = "↑" if diff > 0 else "↓"
    if pct:
        return f"{sign} {abs(diff)*100:.1f}pp"
    return f"{sign} {abs(diff):.1f}"


# ── 1. Plant Snapshot ─────────────────────────────────────────────────────────
def plant_snapshot(period_key: str) -> dict:
    s, e, sp, ep = _date_window(period_key)
    orders = dl.orders.copy()
    orders["Date"] = pd.to_datetime(orders["Date"])

    cur  = _filter(orders, s, e)
    prev = _filter(orders, sp, ep)

    vsm_cur  = cur.groupby("VSM")[["OEE","Availability","Performance","Quality"]].mean()
    vsm_prev = prev.groupby("VSM")[["OEE","Availability","Performance","Quality"]].mean()

    fleet_oee  = float(cur["OEE"].mean())
    p_fleet    = float(prev["OEE"].mean()) if len(prev) > 0 else fleet_oee

    # Machine semaphore counts
    mach_oee = cur.groupby("MachineID")["OEE"].mean()
    green  = int((mach_oee >= 0.80).sum())
    amber  = int(((mach_oee >= 0.70) & (mach_oee < 0.80)).sum())
    red    = int((mach_oee < 0.70).sum())

    vsm_rows = []
    for vsm in ["Alpha", "Beta", "Gamma"]:
        if vsm not in vsm_cur.index:
            continue
        oee_c = float(vsm_cur.loc[vsm, "OEE"])
        oee_p = float(vsm_prev.loc[vsm, "OEE"]) if vsm in vsm_prev.index else oee_c
        vsm_rows.append({
            "vsm": vsm, "oee": oee_c,
            "avail": float(vsm_cur.loc[vsm, "Availability"]),
            "perf":  float(vsm_cur.loc[vsm, "Performance"]),
            "qual":  float(vsm_cur.loc[vsm, "Quality"]),
            "delta": _delta(oee_c, oee_p),
        })

    return {
        "period": PERIODS[period_key]["label"],
        "fleet_oee": fleet_oee,
        "fleet_delta": _delta(fleet_oee, p_fleet),
        "green": green, "amber": amber, "red": red,
        "vsm": vsm_rows,
    }


# ── 2. Critical Machines ──────────────────────────────────────────────────────
def critical_machines(period_key: str, top_n: int = 5) -> dict:
    s, e, sp, ep = _date_window(period_key)
    orders = dl.orders.copy()
    orders["Date"] = pd.to_datetime(orders["Date"])

    cur  = _filter(orders, s, e)
    prev = _filter(orders, sp, ep)

    cur_mach  = cur.groupby("MachineID")["OEE"].mean()
    prev_mach = prev.groupby("MachineID")["OEE"].mean() if len(prev) > 0 else cur_mach

    worst = cur_mach.nsmallest(top_n)
    rows  = []
    for mid, oee_c in worst.items():
        oee_p = float(prev_mach.get(mid, oee_c))
        rows.append({
            "machine_id":   mid,
            "machine_name": dl.NAME_MAP.get(mid, mid),
            "vsm":          dl.VSM_MAP.get(mid, ""),
            "oee":          float(oee_c),
            "delta":        _delta(oee_c, oee_p),
        })

    return {"period": PERIODS[period_key]["label"], "machines": rows}


# ── 3. MTBF Fleet ─────────────────────────────────────────────────────────────
def mtbf_fleet(period_key: str, vsm: str | None = None) -> dict:
    """
    Recency-weighted MTBF is already computed by data_loader for the full
    dataset. For period filtering we show only machines that had at least
    one event in the window and rank by risk_ratio.
    """
    s, e, _, _ = _date_window(period_key)
    ev = dl.events.copy()
    ev["StartDateTime"] = pd.to_datetime(ev["StartDateTime"])
    ev_win = ev[(ev["StartDateTime"] >= s) & (ev["StartDateTime"] <= e) & (~ev["IsPlanned"])]

    active_mids = set(ev_win["MachineID"].unique())
    df = dl.mtbf_df.copy()
    if vsm:
        df = df[df["VSM"] == vsm]
    df = df[df["MachineID"].isin(active_mids)]
    df = df.sort_values("risk_ratio", ascending=False)

    def lvl(r):
        return "🔴 HIGH" if r >= 2.0 else "🟡 MED" if r >= 1.0 else "🟢 LOW"

    rows = [
        {"machine_name": r["MachineName"], "vsm": r["VSM"],
         "mtbf": r["MTBF_shifts"], "mttr": r["MTTR_min"],
         "risk_level": lvl(r["risk_ratio"]), "eff_sample": r["eff_sample"]}
        for _, r in df.iterrows()
    ]
    return {"period": PERIODS[period_key]["label"],
            "vsm": vsm or "All VSMs", "machines": rows}


# ── 4. MTBF Single Machine ────────────────────────────────────────────────────
def mtbf_machine(machine_id: str, period_key: str) -> dict:
    row = dl.mtbf_df[dl.mtbf_df["MachineID"] == machine_id]
    if len(row) == 0:
        return {"error": f"No MTBF data for {machine_id} (needs ≥3 breakdowns)."}
    r = row.iloc[0]
    risk = float(r["risk_ratio"])
    lvl  = "🔴 HIGH" if risk >= 2.0 else "🟡 MEDIUM" if risk >= 1.0 else "🟢 LOW"
    return {
        "period":       PERIODS[period_key]["label"],
        "machine_name": r["MachineName"],
        "vsm":          r["VSM"],
        "mtbf_shifts":  r["MTBF_shifts"],
        "mttr_min":     r["MTTR_min"],
        "avail_th":     r["Avail_theoretical"],
        "since_last":   r["shifts_since_last"],
        "risk_level":   lvl,
        "n_failures":   int(r["n_failures"]),
        "eff_sample":   int(r["eff_sample"]),
        "last_failure": str(r["last_failure"])[:10],
    }


# ── 5. Area Monthly Deviation ─────────────────────────────────────────────────
def area_deviation(area: str, period_key: str) -> dict:
    s, e, _, _ = _date_window(period_key)
    df = dl.perf_df.copy()
    df["Date"] = pd.to_datetime(df["Date"])
    df["Area"] = df["MachineID"].map(dl.AREA_MAP)
    df = df[df["Area"] == area]

    area_mean = float(df["Performance"].mean())
    monthly = (df[(df["Date"] >= s) & (df["Date"] <= e)]
               .groupby(["Year", "month"])["Performance"].mean()
               .reset_index())
    monthly["deviation"] = monthly["Performance"] - area_mean
    monthly["label"] = monthly.apply(
        lambda r: f"{int(r['Year'])}-{int(r['month']):02d}", axis=1)

    rows = [
        {"label": r["label"],
         "performance": round(float(r["Performance"]), 4),
         "deviation": round(float(r["deviation"]), 4)}
        for _, r in monthly.iterrows()
    ]
    return {"period": PERIODS[period_key]["label"],
            "area": area, "area_mean": round(area_mean, 4), "months": rows}


# ── 6. FPY by VSM ─────────────────────────────────────────────────────────────
def fpy_vsm(period_key: str, vsm: str | None = None) -> dict:
    s, e, sp, ep = _date_window(period_key)
    df = dl.qual_df.copy()
    df["Date"] = pd.to_datetime(df["Date"])

    cur  = _filter(df, s, e)
    prev = _filter(df, sp, ep)

    if vsm:
        cur  = cur[cur["VSM"] == vsm]
        prev = prev[prev["VSM"] == vsm]

    vsm_cur  = cur.groupby("VSM")["Quality"].mean()
    vsm_prev = prev.groupby("VSM")["Quality"].mean() if len(prev) > 0 else vsm_cur

    fleet_fpy = float(cur["Quality"].mean())

    vsm_rows = []
    for v in ["Alpha", "Beta", "Gamma"]:
        if v not in vsm_cur.index:
            continue
        c = float(vsm_cur[v])
        p = float(vsm_prev.get(v, c))
        vsm_rows.append({"vsm": v, "fpy": c, "delta": _delta(c, p)})

    # Worst 3 machines
    mach_fpy = cur.groupby("MachineID")["Quality"].mean().nsmallest(3)
    worst = [{"machine_name": dl.NAME_MAP.get(m, m),
              "vsm": dl.VSM_MAP.get(m, ""),
              "fpy": round(float(v), 4)}
             for m, v in mach_fpy.items()]

    return {"period": PERIODS[period_key]["label"],
            "fleet_fpy": fleet_fpy, "vsm": vsm_rows, "worst_machines": worst}


# ── 7. Speed vs Quality Tradeoff ──────────────────────────────────────────────
def tradeoff(period_key: str, vsm: str | None = None) -> dict:
    s, e, _, _ = _date_window(period_key)
    df = dl.qual_df.copy()
    df["Date"] = pd.to_datetime(df["Date"])
    cur = _filter(df, s, e)
    if vsm:
        cur = cur[cur["VSM"] == vsm]

    mach = (cur.groupby("MachineID")
            .agg(performance=("Performance","mean"), quality=("Quality","mean"))
            .reset_index())
    mach["vsm"]  = mach["MachineID"].map(dl.VSM_MAP)
    mach["name"] = mach["MachineID"].map(dl.NAME_MAP)

    pm = float(mach["performance"].median())
    qm = float(mach["quality"].median())

    def quad(p, q):
        if p >= pm and q >= qm: return "Fast & Clean ✅"
        if p >= pm and q <  qm: return "Fast & Dirty ⚠️"
        if p <  pm and q >= qm: return "Slow & Clean 🔵"
        return "Slow & Dirty 🔴"

    quadrants = {"Fast & Clean ✅": [], "Fast & Dirty ⚠️": [],
                 "Slow & Clean 🔵": [], "Slow & Dirty 🔴": []}
    for _, r in mach.iterrows():
        q = quad(r["performance"], r["quality"])
        quadrants[q].append(str(r["name"]))

    return {"period": PERIODS[period_key]["label"],
            "vsm": vsm or "All VSMs",
            "perf_median": round(pm, 4), "qual_median": round(qm, 4),
            "quadrants": quadrants}


# ── 8. Predict Failure (no period) ───────────────────────────────────────────
def predict_failure(machine_id: str, failures_30d: int = 2,
                    days_since_pm: float = 30.0, shift: str = "Morning") -> dict:
    if dl.clf_a is None:
        return {"error": "Model not ready."}
    import numpy as np
    row = {f: 0.0 for f in dl.feat_a}
    row["month"]         = pd.Timestamp.now().month
    row["q3"]            = int(pd.Timestamp.now().month in [7, 8])
    row["dow"]           = pd.Timestamp.now().dayofweek
    row["gap_days"]      = 30.0
    row["days_since_pm"] = days_since_pm
    row["failures_30d"]  = failures_30d
    row["avg_oee_7d"]    = 0.75
    row["avg_avail_7d"]  = 0.85
    row["MinutesDown"]   = 90.0

    mr = dl.mach_enc_a[dl.mach_enc_a["MachineID"] == machine_id]
    for col in mr.columns:
        if col != "MachineID" and col in row:
            row[col] = float(mr.iloc[0][col])

    X     = np.array([[row[f] for f in dl.feat_a]])
    probs = dl.clf_a.predict_proba(X)[0]
    top   = np.argsort(probs)[::-1][:3]

    return {
        "machine_name": dl.NAME_MAP.get(machine_id, machine_id),
        "vsm":          dl.VSM_MAP.get(machine_id, ""),
        "top_3": [{"type": dl.le_a.classes_[i], "prob": round(float(probs[i]), 4)}
                  for i in top],
    }


# ── 9. Defect Risk (no period) ───────────────────────────────────────────────
def defect_risk(machine_id: str, shift: str, product_id: str, dow: int) -> dict:
    if dl.reg_g is None:
        return {"error": "Model not ready."}
    import numpy as np
    SHIFT_NUM = {"Morning": 0, "Evening": 1, "Night": 2}
    row = {f: 0.0 for f in dl.feat_g}
    row["dow"] = dow; row["month"] = 6
    row["is_night"]  = int(shift == "Night")
    row["is_monday"] = int(dow == 0)
    row["shift_code"] = SHIFT_NUM.get(shift, 0)

    sk = f"shift_{shift}"
    if sk in row: row[sk] = 1.0
    pk = f"prod_{product_id}"
    if pk in row: row[pk] = 1.0
    elif "prod_Other" in row: row["prod_Other"] = 1.0

    mr = dl.mach_enc_g[dl.mach_enc_g["MachineID"] == machine_id]
    for col in mr.columns:
        if col != "MachineID" and col in row:
            row[col] = float(mr.iloc[0][col])

    X  = np.array([[row[f] for f in dl.feat_g]])
    dr = float(np.clip(dl.reg_g.predict(X)[0], 0, 1))

    lvl = "🔴 HIGH" if dr >= 0.06 else "🟡 MEDIUM" if dr >= 0.03 else "🟢 LOW"
    rec = ("Run first-article inspection every 30 min." if dr >= 0.06
           else "Schedule mid-shift quality check." if dr >= 0.03
           else "Standard quality protocol applies.")

    return {
        "machine_name": dl.NAME_MAP.get(machine_id, machine_id),
        "vsm":          dl.VSM_MAP.get(machine_id, ""),
        "shift": shift, "product_id": product_id,
        "defect_rate": dr, "risk_level": lvl, "recommendation": rec,
    }


# ── 11. Daily KPI Report (last recorded date) ────────────────────────────────
def daily_kpi_report() -> dict:
    orders = dl.orders.copy()
    orders["Date"] = pd.to_datetime(orders["Date"])
    last_date = orders["Date"].max()
    day_df = orders[orders["Date"] == last_date]

    fleet_oee = float(day_df["OEE"].mean())

    vsm_rows = []
    for vsm in ["Alpha", "Beta", "Gamma"]:
        sub = day_df[day_df["VSM"] == vsm]
        if sub.empty:
            continue
        vsm_rows.append({
            "vsm":   vsm,
            "oee":   round(float(sub["OEE"].mean()), 4),
            "avail": round(float(sub["Availability"].mean()), 4),
            "perf":  round(float(sub["Performance"].mean()), 4),
            "qual":  round(float(sub["Quality"].mean()), 4),
        })

    mach_oee = day_df.groupby("MachineID")["OEE"].mean()
    best_id  = mach_oee.idxmax()
    worst_id = mach_oee.idxmin()

    return {
        "date":      last_date.strftime("%Y-%m-%d"),
        "fleet_oee": round(fleet_oee, 4),
        "vsm":       vsm_rows,
        "best":  {"name": dl.NAME_MAP.get(best_id, best_id),
                  "vsm":  dl.VSM_MAP.get(best_id, ""),
                  "oee":  round(float(mach_oee[best_id]), 4)},
        "worst": {"name": dl.NAME_MAP.get(worst_id, worst_id),
                  "vsm":  dl.VSM_MAP.get(worst_id, ""),
                  "oee":  round(float(mach_oee[worst_id]), 4)},
    }


# ── 10. Weekly Forecast (no period) ──────────────────────────────────────────
def weekly_forecast(machine_id: str, shift: str, product_id: str | None = None,
                    horizon_weeks: int = 2) -> dict:
    if dl.reg_d is None:
        return {"error": "Model not ready."}
    import numpy as np
    DAYS  = ["Monday","Tuesday","Wednesday","Thursday","Friday"]
    SHIFT_NUM = {"Morning": 0, "Evening": 1, "Night": 2}

    plan_row = dl.avg_planned_d[
        (dl.avg_planned_d["MachineID"] == machine_id) &
        (dl.avg_planned_d["Shift"] == shift)]
    avg_plan = float(plan_row["avg_planned"].values[0]) if len(plan_row) > 0 else 100.0

    mr = dl.mach_enc_d[dl.mach_enc_d["MachineID"] == machine_id]
    mach_vals = mr.iloc[0].drop("MachineID").to_dict() if len(mr) > 0 else {}

    prod_vals = {c: 0.0 for c in dl.prod_feat_d}
    pk = f"prod_{product_id}" if product_id else "prod_Other"
    if pk in prod_vals: prod_vals[pk] = 1.0
    elif "prod_Other" in prod_vals: prod_vals["prod_Other"] = 1.0

    shift_vals = {c: 0.0 for c in dl.shift_feat_d}
    sk = f"shift_{shift}"
    if sk in shift_vals: shift_vals[sk] = 1.0

    weeks = []
    for w in range(horizon_weeks):
        for dow in range(5):
            row = {f: 0.0 for f in dl.feat_d}
            row["dow"] = dow; row["month"] = pd.Timestamp.now().month
            row["is_q3"] = 0; row["is_monday"] = int(dow==0); row["is_friday"] = int(dow==4)
            row["shift_code"] = SHIFT_NUM.get(shift, 0)
            for k, v in {**shift_vals, **mach_vals, **prod_vals}.items():
                if k in row: row[k] = float(v)
            X = np.array([[row[f] for f in dl.feat_d]])
            pred = float(dl.reg_d.predict(X)[0])
            expected = avg_plan * pred
            weeks.append({"week": w+1, "day": DAYS[dow],
                          "planned": round(avg_plan,1),
                          "expected": round(expected,1),
                          "gap": round(expected-avg_plan,1),
                          "compliance": round(expected/avg_plan*100,1) if avg_plan>0 else 100.0})

    return {"machine_name": dl.NAME_MAP.get(machine_id, machine_id),
            "vsm": dl.VSM_MAP.get(machine_id, ""), "shift": shift, "weeks": weeks}
