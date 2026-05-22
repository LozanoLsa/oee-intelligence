"""
api/routes/performance.py
Model C — Temporal evolution (VSM × Year, Area × Month deviation)
Model D — Weekly production forecast per machine
"""

from fastapi import APIRouter, HTTPException
import numpy as np
import pandas as pd

from api import data_loader as dl
from api.schemas import (
    VSMYearCell, VSMYearResponse,
    AreaMonthlyPoint, AreaMonthlyResponse,
    ForecastRequest, WeekForecast, ForecastResponse,
)

router = APIRouter(prefix="/performance", tags=["Performance"])

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


# ── Model C — VSM × Year heatmap data ────────────────────────────────────────
@router.get("/evolution/vsm-year", response_model=VSMYearResponse)
def get_vsm_year():
    """
    Average Performance grouped by VSM and Year.
    Used to build the temporal evolution heatmap.
    """
    if dl.perf_df is None:
        raise HTTPException(503, "Performance model not loaded.")

    agg = (dl.perf_df.groupby(["VSM", "Year"])["Performance"]
           .mean().reset_index())

    return VSMYearResponse(data=[
        VSMYearCell(vsm=row["VSM"], year=int(row["Year"]),
                    performance=round(float(row["Performance"]), 4))
        for _, row in agg.iterrows()
    ])


# ── Model C — Area × Month deviation ─────────────────────────────────────────
@router.get("/evolution/area-monthly", response_model=AreaMonthlyResponse)
def get_area_monthly():
    """
    Monthly Performance per Area, expressed as deviation from each area's
    3-year mean. Removes shared seasonal signal — shows area-specific dynamics.
    """
    if dl.perf_df is None:
        raise HTTPException(503, "Performance model not loaded.")

    df = dl.perf_df.copy()
    df["Area"] = df["MachineID"].map(dl.AREA_MAP)

    area_monthly = (df.groupby(["Area", "Year", "month"])["Performance"]
                    .mean().reset_index())
    area_means   = area_monthly.groupby("Area")["Performance"].mean().to_dict()
    area_monthly["deviation"] = (
        area_monthly.apply(lambda r: r["Performance"] - area_means[r["Area"]], axis=1)
    )

    return AreaMonthlyResponse(
        data=[
            AreaMonthlyPoint(
                area=row["Area"],
                year=int(row["Year"]),
                month=int(row["month"]),
                performance=round(float(row["Performance"]), 4),
                deviation=round(float(row["deviation"]), 4),
            )
            for _, row in area_monthly.iterrows()
        ],
        area_means={k: round(v, 4) for k, v in area_means.items()},
    )


# ── Model D — Weekly forecast for a machine ───────────────────────────────────
@router.post("/forecast", response_model=ForecastResponse)
def forecast_production(req: ForecastRequest):
    """
    Predicts expected units produced per day for the next N weeks
    for a given machine + shift combination.
    """
    if dl.reg_d is None:
        raise HTTPException(503, "Performance model not loaded.")

    mid = req.machine_id
    if mid not in dl.VSM_MAP:
        raise HTTPException(404, f"Machine '{mid}' not found.")

    # Average planned qty for this machine + shift
    plan_row = dl.avg_planned_d[
        (dl.avg_planned_d["MachineID"] == mid) &
        (dl.avg_planned_d["Shift"] == req.shift)
    ]
    avg_plan = float(plan_row["avg_planned"].values[0]) if len(plan_row) > 0 else 100.0

    # Machine one-hot row
    mach_row = dl.mach_enc_d[dl.mach_enc_d["MachineID"] == mid]
    mach_vals = {}
    if len(mach_row) > 0:
        mach_vals = mach_row.iloc[0].drop("MachineID").to_dict()

    # Product one-hot (use "Other" bucket if product not in top-15)
    prod_grp  = req.product_id if req.product_id else "Other"
    prod_vals = {c: 0.0 for c in dl.prod_feat_d}
    prod_key  = f"prod_{prod_grp}"
    if prod_key in prod_vals:
        prod_vals[prod_key] = 1.0
    else:
        other_key = "prod_Other"
        if other_key in prod_vals:
            prod_vals[other_key] = 1.0

    SHIFT_MAP_NUM = {"Morning": 0, "Evening": 1, "Night": 2}
    shift_vals = {c: 0.0 for c in dl.shift_feat_d}
    shift_key  = f"shift_{req.shift}"
    if shift_key in shift_vals:
        shift_vals[shift_key] = 1.0

    weeks = []
    for w in range(req.horizon_weeks):
        for dow in range(5):  # Mon-Fri
            row = {f: 0.0 for f in dl.feat_d}
            row["dow"]        = dow
            row["month"]      = pd.Timestamp.now().month
            row["is_q3"]      = int(pd.Timestamp.now().month in [7, 8])
            row["is_monday"]  = int(dow == 0)
            row["is_friday"]  = int(dow == 4)
            row["shift_code"] = SHIFT_MAP_NUM.get(req.shift, 0)

            for k, v in shift_vals.items():
                if k in row:
                    row[k] = v
            for k, v in mach_vals.items():
                if k in row:
                    row[k] = float(v)
            for k, v in prod_vals.items():
                if k in row:
                    row[k] = v

            X = np.array([[row[f] for f in dl.feat_d]])
            pred_perf = float(dl.reg_d.predict(X)[0])
            expected  = avg_plan * pred_perf
            gap       = expected - avg_plan
            compliance = (expected / avg_plan * 100) if avg_plan > 0 else 100.0

            weeks.append(WeekForecast(
                week=w + 1,
                day_of_week=DAYS[dow],
                planned_qty=round(avg_plan, 1),
                expected_qty=round(expected, 1),
                gap=round(gap, 1),
                compliance_pct=round(compliance, 1),
            ))

    return ForecastResponse(
        machine_id=mid,
        machine_name=dl.NAME_MAP.get(mid, mid),
        vsm=dl.VSM_MAP.get(mid, ""),
        shift=req.shift,
        weeks=weeks,
    )
