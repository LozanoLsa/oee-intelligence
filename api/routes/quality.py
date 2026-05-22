"""
api/routes/quality.py
Model E — First Pass Yield by VSM and machine
Model F — Speed vs Quality tradeoff scatter
Model G — Defect risk predictor (Shift × Product)
"""

from fastapi import APIRouter, HTTPException
import numpy as np

from api import data_loader as dl
from api.schemas import (
    VSMFPYCard, MachineFPY, FPYResponse,
    TradeoffPoint, TradeoffResponse,
    RiskPredictRequest, RiskPrediction,
)

router = APIRouter(prefix="/quality", tags=["Quality"])


# ── Model E — FPY by VSM and machine ─────────────────────────────────────────
@router.get("/fpy", response_model=FPYResponse)
def get_fpy(vsm: str | None = None):
    """
    First Pass Yield summary — fleet-wide, by VSM, and by machine.
    Filter by VSM with ?vsm=Alpha|Beta|Gamma
    """
    if dl.mach_fpy is None:
        raise HTTPException(503, "Quality models not loaded.")

    df = dl.mach_fpy.copy()
    if vsm:
        df = df[df["VSM"] == vsm]
        if len(df) == 0:
            raise HTTPException(404, f"No FPY data for VSM '{vsm}'.")

    fleet_fpy = float(df["fpy"].mean())

    vsm_groups = df.groupby("VSM").agg(
        fpy=("fpy", "mean"),
        scrap_units=("scrap_units", "sum"),
        actual_units=("actual_units", "sum"),
        machine_count=("MachineID", "count"),
    ).reset_index()
    vsm_groups["defect_rate"] = vsm_groups["scrap_units"] / vsm_groups["actual_units"]

    vsm_summary = [
        VSMFPYCard(
            vsm=row["VSM"],
            fpy=round(float(row["fpy"]), 4),
            scrap_units=int(row["scrap_units"]),
            actual_units=int(row["actual_units"]),
            defect_rate=round(float(row["defect_rate"]), 4),
            machine_count=int(row["machine_count"]),
        )
        for _, row in vsm_groups.sort_values("fpy").iterrows()
    ]

    machines = [
        MachineFPY(
            machine_id=row["MachineID"],
            machine_name=str(row["MachineName"]),
            vsm=str(row["VSM"]),
            fpy=round(float(row["fpy"]), 4),
            defect_rate=round(float(row["defect_rate"]), 4),
            scrap_units=int(row["scrap_units"]),
        )
        for _, row in df.sort_values("fpy").iterrows()
    ]

    return FPYResponse(
        vsm_summary=vsm_summary,
        fleet_fpy=round(fleet_fpy, 4),
        machines=machines,
    )


# ── Model F — Speed vs Quality scatter ────────────────────────────────────────
@router.get("/tradeoff", response_model=TradeoffResponse)
def get_tradeoff():
    """
    Machine-level Performance vs Quality scatter.
    Quadrants: Fast & Clean / Fast & Dirty / Slow & Clean / Slow & Dirty.
    """
    if dl.qual_df is None:
        raise HTTPException(503, "Quality models not loaded.")

    mach_summary = (
        dl.qual_df.groupby("MachineID")
          .agg(performance=("Performance", "mean"),
               quality=("Quality", "mean"))
          .reset_index()
    )
    mach_summary["area"] = mach_summary["MachineID"].map(dl.AREA_MAP)
    mach_summary["vsm"]  = mach_summary["MachineID"].map(dl.VSM_MAP)
    mach_summary["name"] = mach_summary["MachineID"].map(dl.NAME_MAP)

    perf_med = float(mach_summary["performance"].median())
    qual_med = float(mach_summary["quality"].median())

    def _quadrant(perf, qual):
        fast  = perf >= perf_med
        clean = qual >= qual_med
        if fast and clean:
            return "Fast & Clean"
        if fast and not clean:
            return "Fast & Dirty"
        if not fast and clean:
            return "Slow & Clean"
        return "Slow & Dirty"

    data = [
        TradeoffPoint(
            machine_id=row["MachineID"],
            machine_name=str(row["name"]),
            vsm=str(row["vsm"]),
            area=str(row["area"]),
            performance=round(float(row["performance"]), 4),
            quality=round(float(row["quality"]), 4),
            quadrant=_quadrant(row["performance"], row["quality"]),
        )
        for _, row in mach_summary.iterrows()
    ]

    return TradeoffResponse(
        data=data,
        perf_median=round(perf_med, 4),
        qual_median=round(qual_med, 4),
    )


# ── Model G — Defect risk predictor ──────────────────────────────────────────
@router.post("/risk", response_model=RiskPrediction)
def predict_risk(req: RiskPredictRequest):
    """
    Predict defect rate for a given machine + shift + product combination.
    Returns risk level and a concrete recommendation.
    """
    if dl.reg_g is None:
        raise HTTPException(503, "Quality model not loaded.")

    mid = req.machine_id
    if mid not in dl.VSM_MAP:
        raise HTTPException(404, f"Machine '{mid}' not found.")

    SHIFT_MAP_NUM = {"Morning": 0, "Evening": 1, "Night": 2}

    # Machine one-hot
    mach_row = dl.mach_enc_g[dl.mach_enc_g["MachineID"] == mid]
    mach_vals = {}
    if len(mach_row) > 0:
        mach_vals = mach_row.iloc[0].drop("MachineID").to_dict()

    # Shift one-hot
    shift_vals = {c: 0.0 for c in dl.shift_feat_g}
    shift_key  = f"shift_{req.shift}"
    if shift_key in shift_vals:
        shift_vals[shift_key] = 1.0

    # Product one-hot
    prod_vals = {c: 0.0 for c in dl.prod_feat_g}
    prod_key  = f"prod_{req.product_id}"
    if prod_key in prod_vals:
        prod_vals[prod_key] = 1.0
    else:
        if "prod_Other" in prod_vals:
            prod_vals["prod_Other"] = 1.0

    row = {f: 0.0 for f in dl.feat_g}
    row["dow"]        = req.day_of_week
    row["month"]      = 6   # neutral month
    row["is_night"]   = int(req.shift == "Night")
    row["is_monday"]  = int(req.day_of_week == 0)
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

    X           = np.array([[row[f] for f in dl.feat_g]])
    defect_rate = float(dl.reg_g.predict(X)[0])
    defect_rate = max(0.0, min(defect_rate, 1.0))

    if defect_rate >= 0.06:
        risk_level     = "HIGH"
        recommendation = (
            f"High defect risk ({defect_rate:.1%}) on {req.shift} shift. "
            "Run a first-article inspection every 30 min and verify tool condition."
        )
    elif defect_rate >= 0.03:
        risk_level     = "MEDIUM"
        recommendation = (
            f"Moderate defect risk ({defect_rate:.1%}). "
            "Schedule mid-shift quality check and monitor scrap trend."
        )
    else:
        risk_level     = "LOW"
        recommendation = (
            f"Low defect risk ({defect_rate:.1%}). "
            "Standard quality protocol applies."
        )

    return RiskPrediction(
        machine_id=mid,
        machine_name=dl.NAME_MAP.get(mid, mid),
        shift=req.shift,
        product_id=req.product_id,
        predicted_defect_rate=round(defect_rate, 4),
        risk_level=risk_level,
        recommendation=recommendation,
    )
