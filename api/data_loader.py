"""
api/data_loader.py
Loads all CSVs and trains all 7 ML models once on API startup.
No Streamlit dependency — pure Python / scikit-learn.
"""

from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.preprocessing import LabelEncoder

DATA_DIR = Path(__file__).parent.parent / "data"
REF_DATE = pd.Timestamp("2024-12-31")
SHIFT_MAP = {"Morning": 0, "Evening": 1, "Night": 2}


# ── Loaded once and shared across all routes ──────────────────────────────────
orders   = None
events   = None
machines = None
products = None
catalog  = None

VSM_MAP  = {}
AREA_MAP = {}
TYPE_MAP = {}
NAME_MAP = {}

# Model A — failure type classifier
clf_a      = None
feat_a     = None
le_a       = None
mach_enc_a = None

# Model B — MTBF per machine
mtbf_df    = None

# Models C / D — performance
reg_d         = None
feat_d        = None
mach_enc_d    = None
shift_feat_d  = None
prod_feat_d   = None
baseline_d    = None
avg_planned_d = None
perf_df       = None   # full orders df with engineered features

# Models E / F / G — quality
reg_g        = None
feat_g       = None
mach_enc_g   = None
shift_feat_g = None
prod_feat_g  = None
mach_fpy     = None
shift_fpy    = None
prod_fpy     = None
qual_df      = None   # full orders df with quality features


def load_and_train() -> None:
    """Called once by FastAPI lifespan on startup."""
    global orders, events, machines, products, catalog
    global VSM_MAP, AREA_MAP, TYPE_MAP, NAME_MAP
    global clf_a, feat_a, le_a, mach_enc_a
    global mtbf_df
    global reg_d, feat_d, mach_enc_d, shift_feat_d, prod_feat_d
    global baseline_d, avg_planned_d, perf_df
    global reg_g, feat_g, mach_enc_g, shift_feat_g, prod_feat_g
    global mach_fpy, shift_fpy, prod_fpy, qual_df

    # ── 1. Load CSVs ─────────────────────────────────────────────────────────
    orders   = pd.read_csv(DATA_DIR / "Ordenes_Produccion_OEE.csv",
                           parse_dates=["Date", "StartDateTime", "EndDateTime"])
    events   = pd.read_csv(DATA_DIR / "Paros_Eventos_OEE.csv",
                           parse_dates=["StartDateTime", "EndDateTime"])
    machines = pd.read_csv(DATA_DIR / "Maquinas_OEE.csv")
    products = pd.read_csv(DATA_DIR / "Productos_OEE.csv")
    catalog  = pd.read_csv(DATA_DIR / "Catalogo_Paros_OEE.csv")

    orders["Year"] = orders["Date"].dt.year
    orders = orders.merge(
        machines[["MachineID", "VSM", "MachineName", "MachineType"]], on="MachineID", how="left")
    orders = orders.merge(
        products[["ProductID", "PartNumber", "ProductName", "IdealCycleTime_min"]],
        on="ProductID", how="left")
    events = events.merge(
        catalog[["DowntimeTypeID", "Category", "TypeName"]], on="DowntimeTypeID", how="left")

    VSM_MAP  = machines.set_index("MachineID")["VSM"].to_dict()
    AREA_MAP = machines.set_index("MachineID")["Area"].to_dict()
    TYPE_MAP = machines.set_index("MachineID")["MachineType"].to_dict()
    NAME_MAP = machines.set_index("MachineID")["MachineName"].to_dict()

    # ── 2. Shared machine encoding ───────────────────────────────────────────
    def _mach_enc(machines_df):
        mach = machines_df[["MachineID", "VSM", "Area", "MachineType", "YearInstalled"]].copy()
        mach["machine_age"] = REF_DATE.year - mach["YearInstalled"]
        enc = pd.get_dummies(mach, columns=["VSM", "Area", "MachineType"]).drop(
            columns=["YearInstalled"], errors="ignore")
        feat_cols = [c for c in enc.columns if c != "MachineID"]
        return enc, feat_cols

    # ── 3. Model A + B (Availability) ────────────────────────────────────────
    _train_availability(machines)

    # ── 4. Models C + D (Performance) ────────────────────────────────────────
    _train_performance(machines)

    # ── 5. Models E + F + G (Quality) ────────────────────────────────────────
    _train_quality(machines)

    print("API: all models trained and ready.")


# ─────────────────────────────────────────────────────────────────────────────
# Internal training helpers
# ─────────────────────────────────────────────────────────────────────────────

def _mach_encoded(machines_df):
    mach = machines_df[["MachineID", "VSM", "Area", "MachineType", "YearInstalled"]].copy()
    mach["machine_age"] = REF_DATE.year - mach["YearInstalled"]
    enc = pd.get_dummies(mach, columns=["VSM", "Area", "MachineType"]).drop(
        columns=["YearInstalled"], errors="ignore")
    feat_cols = [c for c in enc.columns if c != "MachineID"]
    return enc, feat_cols


def _train_availability(machines_df):
    global clf_a, feat_a, le_a, mach_enc_a, mtbf_df

    enc, mach_feat_cols = _mach_encoded(machines_df)
    mach_enc_a = enc

    unpl = events[~events["IsPlanned"]].copy()
    unpl["StartDateTime"] = pd.to_datetime(unpl["StartDateTime"])
    unpl = unpl.sort_values(["MachineID", "StartDateTime"]).reset_index(drop=True)

    plan = events[events["IsPlanned"]].copy()
    plan["StartDateTime"] = pd.to_datetime(plan["StartDateTime"])

    ord_daily = orders.groupby(["MachineID", "Date"]).agg(
        oee=("OEE", "mean"), avail=("Availability", "mean")
    ).reset_index()
    ord_daily["Date"] = pd.to_datetime(ord_daily["Date"])

    unpl["month"] = unpl["StartDateTime"].dt.month
    unpl["q3"]    = unpl["month"].isin([7, 8]).astype(int)
    unpl["dow"]   = unpl["StartDateTime"].dt.dayofweek
    unpl["gap_days"] = (
        unpl.groupby("MachineID")["StartDateTime"]
            .diff().dt.total_seconds().div(86400)
    ).fillna(30.0)

    pm_sorted = (plan.sort_values("StartDateTime")[["MachineID", "StartDateTime"]]
                 .rename(columns={"StartDateTime": "pm_dt"}))
    left_for_merge = (unpl[["MachineID", "StartDateTime"]]
                      .reset_index()
                      .sort_values("StartDateTime"))
    tmp = pd.merge_asof(left_for_merge, pm_sorted,
                        left_on="StartDateTime", right_on="pm_dt",
                        by="MachineID", direction="backward")
    tmp["days_since_pm"] = (
        tmp["StartDateTime"] - tmp["pm_dt"]
    ).dt.total_seconds().div(86400).fillna(90).clip(0, 120)
    unpl = unpl.merge(
        tmp[["index", "days_since_pm"]].rename(columns={"index": "_i"}),
        left_index=True, right_on="_i", how="left"
    ).drop(columns="_i")

    unpl = unpl.sort_values(["MachineID", "StartDateTime"]).reset_index(drop=True)

    def _count_30d(g):
        s = g.set_index("StartDateTime")["MinutesDown"]
        return (s.rolling("30D", closed="left").count()
                  .fillna(0).astype(int).reset_index(drop=True))

    unpl["failures_30d"] = (
        unpl.groupby("MachineID", group_keys=False)
            .apply(_count_30d, include_groups=False)
            .reset_index(drop=True)
    )

    ord_roll = (
        ord_daily.sort_values(["MachineID", "Date"])
                 .set_index("Date")
                 .groupby("MachineID")[["oee", "avail"]]
                 .rolling("7D", closed="left").mean()
                 .reset_index()
                 .rename(columns={"oee": "oee_7d", "avail": "avail_7d", "Date": "_date"})
    )
    unpl["_date"] = unpl["StartDateTime"].dt.normalize()
    unpl = (unpl.merge(ord_roll[["MachineID", "_date", "oee_7d", "avail_7d"]],
                       on=["MachineID", "_date"], how="left").drop(columns="_date"))
    unpl["avg_oee_7d"]   = unpl["oee_7d"].fillna(0.70)
    unpl["avg_avail_7d"] = unpl["avail_7d"].fillna(0.80)
    unpl = unpl.drop(columns=["oee_7d", "avail_7d"], errors="ignore")
    unpl = unpl.merge(enc, on="MachineID", how="left")

    FEAT_COLS = (["month", "q3", "dow", "gap_days", "days_since_pm",
                  "failures_30d", "avg_oee_7d", "avg_avail_7d", "MinutesDown"]
                 + mach_feat_cols)

    X  = unpl[FEAT_COLS].fillna(0)
    le = LabelEncoder()
    y  = le.fit_transform(unpl["TypeName"].fillna("Unknown"))

    clf = RandomForestClassifier(
        n_estimators=100, max_depth=10, random_state=42,
        n_jobs=-1, class_weight="balanced", min_samples_leaf=5)
    clf.fit(X, y)

    clf_a  = clf
    feat_a = FEAT_COLS
    le_a   = le

    # Model B — MTBF
    BREAKDOWN_MIN  = 60
    HALF_LIFE_DAYS = 180
    _lambda        = np.log(2) / HALF_LIFE_DAYS
    unpl_bd        = unpl[unpl["MinutesDown"] >= BREAKDOWN_MIN].copy()

    rows = []
    for mid in unpl["MachineID"].unique():
        mev = unpl_bd[unpl_bd["MachineID"] == mid].sort_values("StartDateTime")
        if len(mev) < 3:
            continue
        gaps_sh   = mev["StartDateTime"].diff().dt.total_seconds().dropna().div(3600 * 8)
        gap_dates = mev["StartDateTime"].iloc[1:]
        days_ago_gap = (REF_DATE - gap_dates).dt.total_seconds().div(86400).values
        w_gap  = np.exp(-_lambda * days_ago_gap)
        w_gap  = w_gap / w_gap.sum()
        mtbf_sh = float(np.dot(gaps_sh.values, w_gap))

        days_ago_ev = (REF_DATE - mev["StartDateTime"]).dt.total_seconds().div(86400).values
        w_ev    = np.exp(-_lambda * days_ago_ev)
        w_ev    = w_ev / w_ev.sum()
        mttr_min = float(np.dot(mev["MinutesDown"].values, w_ev))

        w_raw = np.exp(-_lambda * days_ago_ev)
        ess   = int(round((w_raw.sum() ** 2) / (w_raw ** 2).sum()))

        last_ev  = mev["StartDateTime"].max()
        since_sh = max((REF_DATE - last_ev).total_seconds() / (3600 * 8), 0.0)
        risk     = min(since_sh / max(mtbf_sh, 0.5), 3.0)
        mtbf_h   = mtbf_sh * 8
        mttr_h   = mttr_min / 60
        avail_th = mtbf_h / (mtbf_h + mttr_h) if (mtbf_h + mttr_h) > 0 else 1.0

        rows.append({
            "MachineID":         mid,
            "VSM":               VSM_MAP.get(mid, ""),
            "MachineName":       NAME_MAP.get(mid, mid),
            "MTBF_shifts":       round(mtbf_sh, 1),
            "MTTR_min":          round(mttr_min, 1),
            "Avail_theoretical": round(avail_th, 4),
            "shifts_since_last": round(since_sh, 1),
            "risk_ratio":        round(risk, 3),
            "n_failures":        len(mev),
            "eff_sample":        ess,
            "last_failure":      last_ev.isoformat(),
        })
    mtbf_df = pd.DataFrame(rows)


def _train_performance(machines_df):
    global reg_d, feat_d, mach_enc_d, shift_feat_d, prod_feat_d
    global baseline_d, avg_planned_d, perf_df

    enc, mach_feat_cols = _mach_encoded(machines_df)
    mach_enc_d = enc

    df = orders.copy()
    df["Date"]       = pd.to_datetime(df["Date"])
    df["dow"]        = df["Date"].dt.dayofweek
    df["month"]      = df["Date"].dt.month
    df["is_q3"]      = df["month"].isin([7, 8]).astype(int)
    df["is_monday"]  = (df["dow"] == 0).astype(int)
    df["is_friday"]  = (df["dow"] == 4).astype(int)
    df["shift_code"] = df["Shift"].map(SHIFT_MAP)

    shift_dummies   = pd.get_dummies(df["Shift"], prefix="shift")
    shift_feat_d    = list(shift_dummies.columns)
    df = pd.concat([df, shift_dummies], axis=1)
    df = df.merge(enc, on="MachineID", how="left")

    top_prods      = df["ProductID"].value_counts().head(15).index
    df["prod_grp"] = df["ProductID"].where(df["ProductID"].isin(top_prods), "Other")
    prod_dummies   = pd.get_dummies(df["prod_grp"], prefix="prod")
    prod_feat_d    = list(prod_dummies.columns)
    df = pd.concat([df, prod_dummies], axis=1)

    FEAT_COLS = (["dow", "month", "is_q3", "is_monday", "is_friday", "shift_code"]
                 + shift_feat_d + mach_feat_cols + prod_feat_d)

    X = df[FEAT_COLS].fillna(0)
    y = df["Performance"].values

    reg = RandomForestRegressor(
        n_estimators=100, max_depth=10, random_state=42,
        n_jobs=-1, min_samples_leaf=5)
    reg.fit(X, y)

    reg_d   = reg
    feat_d  = FEAT_COLS
    perf_df = df

    baseline_d = (
        df.groupby(["MachineID", "Shift", "dow"])["Performance"]
          .mean().reset_index()
          .rename(columns={"Performance": "hist_perf"})
    )
    avg_planned_d = (
        df.groupby(["MachineID", "Shift"])["PlannedQty"]
          .mean().reset_index()
          .rename(columns={"PlannedQty": "avg_planned"})
    )


def _train_quality(machines_df):
    global reg_g, feat_g, mach_enc_g, shift_feat_g, prod_feat_g
    global mach_fpy, shift_fpy, prod_fpy, qual_df

    enc, mach_feat_cols = _mach_encoded(machines_df)
    mach_enc_g = enc

    df = orders.copy()
    df["Date"]        = pd.to_datetime(df["Date"])
    df["dow"]         = df["Date"].dt.dayofweek
    df["month"]       = df["Date"].dt.month
    df["is_night"]    = (df["Shift"] == "Night").astype(int)
    df["is_monday"]   = (df["dow"] == 0).astype(int)
    df["shift_code"]  = df["Shift"].map(SHIFT_MAP)
    df["defect_rate"] = df["ScrapQty"] / df["ActualQty"].replace(0, pd.NA)
    df = df.dropna(subset=["defect_rate"])

    shift_dummies   = pd.get_dummies(df["Shift"], prefix="shift")
    shift_feat_g    = list(shift_dummies.columns)
    df = pd.concat([df, shift_dummies], axis=1)
    df = df.merge(enc, on="MachineID", how="left")

    top_prods      = df["ProductID"].value_counts().head(15).index
    df["prod_grp"] = df["ProductID"].where(df["ProductID"].isin(top_prods), "Other")
    prod_dummies   = pd.get_dummies(df["prod_grp"], prefix="prod")
    prod_feat_g    = list(prod_dummies.columns)
    df = pd.concat([df, prod_dummies], axis=1)

    FEAT_COLS = (["dow", "month", "is_night", "is_monday", "shift_code"]
                 + shift_feat_g + mach_feat_cols + prod_feat_g)

    X = df[FEAT_COLS].fillna(0)
    y = df["defect_rate"].values

    reg = RandomForestRegressor(
        n_estimators=100, max_depth=10, random_state=42,
        n_jobs=-1, min_samples_leaf=5)
    reg.fit(X, y)

    reg_g   = reg
    feat_g  = FEAT_COLS
    qual_df = df

    mach_fpy = (
        df.groupby("MachineID")
          .agg(fpy=("Quality", "mean"),
               scrap_units=("ScrapQty", "sum"),
               actual_units=("ActualQty", "sum"))
          .assign(defect_rate=lambda d: d["scrap_units"] / d["actual_units"])
          .reset_index()
    )
    mach_fpy["VSM"]      = mach_fpy["MachineID"].map(VSM_MAP)
    mach_fpy["MachineName"] = mach_fpy["MachineID"].map(NAME_MAP)

    shift_fpy = (
        df.groupby(["MachineID", "Shift"])
          .agg(fpy=("Quality", "mean"), scrap=("ScrapQty", "sum"))
          .reset_index()
    )
    prod_fpy = (
        df.groupby(["MachineID", "ProductID"])
          .agg(defect_rate=("defect_rate", "mean"),
               scrap=("ScrapQty", "sum"),
               n=("OrderID", "count"))
          .reset_index()
    )
