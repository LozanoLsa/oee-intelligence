"""
api/schemas.py — Pydantic request/response models for all endpoints.
"""

from typing import Literal, Optional
from pydantic import BaseModel, Field


# ── Shared ────────────────────────────────────────────────────────────────────

class HealthResponse(BaseModel):
    status: str
    models_loaded: bool
    data_rows: int


# ── Availability ──────────────────────────────────────────────────────────────

class FailurePredictRequest(BaseModel):
    machine_id: str = Field(..., example="LINE_03")
    failures_30d: int = Field(default=2, ge=0, description="Failures in last 30 days")
    avg_oee_7d: float = Field(default=0.75, ge=0.0, le=1.0, description="Avg OEE last 7 days")
    avg_avail_7d: float = Field(default=0.85, ge=0.0, le=1.0)
    days_since_pm: float = Field(default=30.0, ge=0.0, description="Days since last PM")
    minutes_down: float = Field(default=90.0, ge=0.0, description="Duration of current stop")
    shift: Literal["Morning", "Evening", "Night"] = "Morning"


class FailurePrediction(BaseModel):
    failure_type: str
    probability: float
    top_3: list[dict]
    machine_id: str
    vsm: str


class MTBFMachine(BaseModel):
    machine_id: str
    machine_name: str
    vsm: str
    mtbf_shifts: float
    mttr_min: float
    avail_theoretical: float
    shifts_since_last: float
    risk_ratio: float
    risk_level: Literal["HIGH", "MEDIUM", "LOW"]
    n_failures: int
    eff_sample: int
    last_failure: str


class MTBFResponse(BaseModel):
    machines: list[MTBFMachine]
    total: int


# ── Performance ───────────────────────────────────────────────────────────────

class VSMYearCell(BaseModel):
    vsm: str
    year: int
    performance: float


class VSMYearResponse(BaseModel):
    data: list[VSMYearCell]


class AreaMonthlyPoint(BaseModel):
    area: str
    year: int
    month: int
    performance: float
    deviation: float   # vs area 3-year mean


class AreaMonthlyResponse(BaseModel):
    data: list[AreaMonthlyPoint]
    area_means: dict[str, float]


class ForecastRequest(BaseModel):
    machine_id: str = Field(..., example="LINE_01")
    shift: Literal["Morning", "Evening", "Night"] = "Morning"
    product_id: Optional[str] = Field(default=None, example="PROD_003")
    horizon_weeks: int = Field(default=4, ge=1, le=12)


class WeekForecast(BaseModel):
    week: int
    day_of_week: str
    planned_qty: float
    expected_qty: float
    gap: float
    compliance_pct: float


class ForecastResponse(BaseModel):
    machine_id: str
    machine_name: str
    vsm: str
    shift: str
    weeks: list[WeekForecast]


# ── Quality ───────────────────────────────────────────────────────────────────

class VSMFPYCard(BaseModel):
    vsm: str
    fpy: float
    scrap_units: int
    actual_units: int
    defect_rate: float
    machine_count: int


class MachineFPY(BaseModel):
    machine_id: str
    machine_name: str
    vsm: str
    fpy: float
    defect_rate: float
    scrap_units: int


class FPYResponse(BaseModel):
    vsm_summary: list[VSMFPYCard]
    fleet_fpy: float
    machines: list[MachineFPY]


class TradeoffPoint(BaseModel):
    machine_id: str
    machine_name: str
    vsm: str
    area: str
    performance: float
    quality: float
    quadrant: Literal["Fast & Clean", "Fast & Dirty", "Slow & Clean", "Slow & Dirty"]


class TradeoffResponse(BaseModel):
    data: list[TradeoffPoint]
    perf_median: float
    qual_median: float


class RiskPredictRequest(BaseModel):
    machine_id: str = Field(..., example="LINE_20")
    shift: Literal["Morning", "Evening", "Night"] = "Night"
    product_id: str = Field(..., example="PROD_005")
    day_of_week: int = Field(default=0, ge=0, le=6, description="0=Mon, 6=Sun")


class RiskPrediction(BaseModel):
    machine_id: str
    machine_name: str
    shift: str
    product_id: str
    predicted_defect_rate: float
    risk_level: Literal["HIGH", "MEDIUM", "LOW"]
    recommendation: str
