"""
api/routes/availability.py
Model A — Failure type prediction
Model B — Recency-weighted MTBF / MTTR per machine
"""

from fastapi import APIRouter, HTTPException
import numpy as np
import pandas as pd

from api import data_loader as dl
from api.schemas import (
    FailurePredictRequest, FailurePrediction,
    MTBFMachine, MTBFResponse,
)

router = APIRouter(prefix="/availability", tags=["Availability"])

SHIFT_MAP = {"Morning": 0, "Evening": 1, "Night": 2}


# ── Model A — Predict next failure type ──────────────────────────────────────
@router.post("/predict", response_model=FailurePrediction)
def predict_failure(req: FailurePredictRequest):
    """
    Given a machine and its current context, predict which type of failure
    is most likely to occur next.
    """
    if dl.clf_a is None:
        raise HTTPException(503, "Models not loaded yet.")

    mid = req.machine_id
    if mid not in dl.VSM_MAP:
        raise HTTPException(404, f"Machine '{mid}' not found.")

    # Build feature row — align to training feature order
    row = {f: 0.0 for f in dl.feat_a}
    row["month"]         = pd.Timestamp.now().month
    row["q3"]            = int(pd.Timestamp.now().month in [7, 8])
    row["dow"]           = pd.Timestamp.now().dayofweek
    row["gap_days"]      = 30.0
    row["days_since_pm"] = req.days_since_pm
    row["failures_30d"]  = req.failures_30d
    row["avg_oee_7d"]    = req.avg_oee_7d
    row["avg_avail_7d"]  = req.avg_avail_7d
    row["MinutesDown"]   = req.minutes_down

    # Fill machine one-hot from encoder
    mach_row = dl.mach_enc_a[dl.mach_enc_a["MachineID"] == mid]
    if len(mach_row) > 0:
        for col in mach_row.columns:
            if col != "MachineID" and col in row:
                row[col] = float(mach_row.iloc[0][col])

    X = np.array([[row[f] for f in dl.feat_a]])
    probs = dl.clf_a.predict_proba(X)[0]

    top_idx  = np.argsort(probs)[::-1][:3]
    top_3    = [{"failure_type": dl.le_a.classes_[i],
                 "probability": round(float(probs[i]), 4)}
                for i in top_idx]

    return FailurePrediction(
        failure_type=top_3[0]["failure_type"],
        probability=top_3[0]["probability"],
        top_3=top_3,
        machine_id=mid,
        vsm=dl.VSM_MAP.get(mid, ""),
    )


# ── Model B — MTBF fleet table ────────────────────────────────────────────────
@router.get("/mtbf", response_model=MTBFResponse)
def get_mtbf(vsm: str | None = None):
    """
    Returns recency-weighted MTBF and MTTR for all machines.
    Filter by VSM with ?vsm=Alpha|Beta|Gamma
    """
    if dl.mtbf_df is None or len(dl.mtbf_df) == 0:
        raise HTTPException(503, "MTBF data not available.")

    df = dl.mtbf_df.copy()
    if vsm:
        df = df[df["VSM"] == vsm]
        if len(df) == 0:
            raise HTTPException(404, f"No MTBF data for VSM '{vsm}'.")

    def _risk_level(r):
        if r >= 2.0:
            return "HIGH"
        if r >= 1.0:
            return "MEDIUM"
        return "LOW"

    machines = [
        MTBFMachine(
            machine_id=row["MachineID"],
            machine_name=row["MachineName"],
            vsm=row["VSM"],
            mtbf_shifts=row["MTBF_shifts"],
            mttr_min=row["MTTR_min"],
            avail_theoretical=row["Avail_theoretical"],
            shifts_since_last=row["shifts_since_last"],
            risk_ratio=row["risk_ratio"],
            risk_level=_risk_level(row["risk_ratio"]),
            n_failures=int(row["n_failures"]),
            eff_sample=int(row["eff_sample"]),
            last_failure=str(row["last_failure"]),
        )
        for _, row in df.sort_values("risk_ratio", ascending=False).iterrows()
    ]

    return MTBFResponse(machines=machines, total=len(machines))


@router.get("/mtbf/{machine_id}", response_model=MTBFMachine)
def get_mtbf_machine(machine_id: str):
    """MTBF detail for a single machine."""
    if dl.mtbf_df is None:
        raise HTTPException(503, "MTBF data not available.")

    row = dl.mtbf_df[dl.mtbf_df["MachineID"] == machine_id]
    if len(row) == 0:
        raise HTTPException(404, f"No MTBF data for '{machine_id}' (needs ≥3 breakdowns).")

    r = row.iloc[0]
    risk = float(r["risk_ratio"])
    risk_level = "HIGH" if risk >= 2.0 else "MEDIUM" if risk >= 1.0 else "LOW"

    return MTBFMachine(
        machine_id=r["MachineID"],
        machine_name=r["MachineName"],
        vsm=r["VSM"],
        mtbf_shifts=r["MTBF_shifts"],
        mttr_min=r["MTTR_min"],
        avail_theoretical=r["Avail_theoretical"],
        shifts_since_last=r["shifts_since_last"],
        risk_ratio=r["risk_ratio"],
        risk_level=risk_level,
        n_failures=int(r["n_failures"]),
        eff_sample=int(r["eff_sample"]),
        last_failure=str(r["last_failure"]),
    )
