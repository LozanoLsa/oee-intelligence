"""
app.py — OEE Dashboard — Planta Monterrey
3-tab dashboard: VSM Overview · Operational View · Historical (3 years)
Run: streamlit run app.py
"""

import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import plotly.express as px
from pathlib import Path

# ── Page config ───────────────────────────────────────────────────────────────
st.set_page_config(
    page_title="OEE Dashboard — Planta Monterrey",
    page_icon="⚙",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Color palette ─────────────────────────────────────────────────────────────
BG     = "#0D1B2A"
CARD   = "#1E2D3D"
ACCENT = "#F4A72A"
BLUE   = "#4C9BE8"
GREEN  = "#2ECC71"
RED    = "#E74C3C"
PURPLE = "#9B59B6"
TEAL   = "#1ABC9C"
GRAY   = "#7F8C8D"
TEXT   = "#D0D8E4"

VSM_COLOR = {"Alpha": BLUE, "Beta": RED, "Gamma": GREEN}

# ── Display names: internal ID → UI label ─────────────────────────────────────
DISPLAY_NAME = {
    # Machining
    "LINE_01": "CNC-A1",  "LINE_02": "CNC-A2",  "LINE_09": "CNC-A3",
    "LINE_10": "CNC-A4",  "LINE_11": "CNC-A5",
    "LINE_03": "CNC-B1",  "LINE_04": "LT-B1",   "LINE_07": "CNC-B2",  "LINE_12": "CNC-B3",
    "LINE_05": "CNC-G1",  "LINE_06": "VMC-G1",  "LINE_08": "CNC-G2",
    # Painting
    "LINE_13": "PB-A1",   "LINE_14": "PB-A2",   "LINE_15": "CF-A1",
    "LINE_16": "PB-B1",   "LINE_17": "CF-B1",
    "LINE_18": "PB-G1",   "LINE_19": "CF-G1",
    # Assembly
    "LINE_20": "AS-A1",   "LINE_21": "AS-A2",   "LINE_22": "AS-A3",   "LINE_23": "AS-A4",
    "LINE_24": "AS-A5",   "LINE_25": "AS-A6",   "LINE_26": "AS-A7",   "LINE_27": "AS-A8",
    "LINE_28": "AS-B1",   "LINE_29": "AS-B2",   "LINE_30": "AS-B3",
    "LINE_31": "AS-B4",   "LINE_32": "AS-B5",
    "LINE_33": "AS-G1",   "LINE_34": "AS-G2",   "LINE_35": "AS-G3",
}

# ── Machine brand / model ─────────────────────────────────────────────────────
MACHINE_BRANDS = {
    # Machining
    "LINE_01": "Mazak NEXUS 510C",      "LINE_02": "Mazak NEXUS 510C-II",
    "LINE_09": "Mazak NEXUS 630C",      "LINE_10": "Mazak QT-PRIMOS 200",
    "LINE_11": "Mazak QT-PRIMOS 250",
    "LINE_03": "Okuma LB3000 EXII",     "LINE_04": "Okuma LB4000 EX",
    "LINE_07": "Fanuc α-D14 MiB",       "LINE_12": "Okuma LB3000 M",
    "LINE_05": "Haas VF-3",             "LINE_06": "Okuma MB-56VA",
    "LINE_08": "Haas VF-4SS",
    # Painting
    "LINE_13": "Nordson Spectrum 3",    "LINE_14": "Nordson Spectrum 3",
    "LINE_15": "Daifuku CB-RGV",
    "LINE_16": "Binks AutoJet 2500",    "LINE_17": "Jervis B. Webb",
    "LINE_18": "Nordson ProBlue 10",    "LINE_19": "Hytrol E-Z Bed",
    # Assembly
    "LINE_20": "Emerson AutoStation",   "LINE_21": "Emerson AutoStation",
    "LINE_22": "Emerson AutoStation",   "LINE_23": "Emerson AutoStation",
    "LINE_24": "Destaco 82D-3",         "LINE_25": "Destaco 82D-3",
    "LINE_26": "Destaco 82D-3",         "LINE_27": "Destaco 82D-3",
    "LINE_28": "Festo FTR-Series",      "LINE_29": "Festo FTR-Series",
    "LINE_30": "Festo FTR-Series",      "LINE_31": "Festo FTR-Series",
    "LINE_32": "Festo FTR-Series",
    "LINE_33": "ATI QC-Series",         "LINE_34": "ATI QC-Series",
    "LINE_35": "ATI QC-Series",
}

# ── OEE targets by production area (one target per area = VSM-flow logic) ────
OEE_TARGET_BY_AREA = {
    "Machining": 0.85,   # automated / CNC-heavy
    "Painting":  0.78,   # chemical / temperature dependent
    "Assembly":  0.76,   # higher manual variability
}
# Setup targets remain technology-specific (inherent to machine type)
SETUP_TARGET_MIN = {
    "CNC": 45, "Lathe": 60, "VMC": 30,
    "PaintBooth": 20, "Conveyor": 15, "Assembly": 25,
}

# ── SCADA labels per machine type ─────────────────────────────────────────────
_M = [("Spindle Speed","rpm"), ("Feed Rate","mm/min"), ("Cutting Force","N"),
      ("Vibration","mm/s"), ("Coolant Temp","°C"), ("Hydraulic Press.","bar"),
      ("Air Pressure","bar"), ("Power","kW")]
SCADA_LABELS = {
    "CNC":        _M, "Lathe": _M, "VMC": _M,
    "PaintBooth": [("Atomizer Speed","rpm"), ("Conveyor Speed","mm/min"),
                   ("Spray Pressure","bar"), ("Vibration","mm/s"),
                   ("Booth Temp","°C"), ("Paint Pressure","bar"),
                   ("Air Pressure","bar"), ("Power","kW")],
    "Conveyor":   [("Drive Speed","rpm"), ("Line Speed","mm/min"),
                   ("Chain Tension","N"), ("Vibration","mm/s"),
                   ("Ambient Temp","°C"), ("Hydraulic Press.","bar"),
                   ("Air Pressure","bar"), ("Power","kW")],
    "Assembly":   [("Tool Speed","rpm"), ("Feed Rate","mm/min"),
                   ("Clamp Force","N"), ("Vibration","mm/s"),
                   ("Station Temp","°C"), ("Hydraulic Press.","bar"),
                   ("Air Pressure","bar"), ("Power","kW")],
}

# ── Shift constants ───────────────────────────────────────────────────────────
SHIFT_START_HOUR = {"Morning": 6, "Evening": 14, "Night": 22}
SHIFT_TIMES      = {"Morning": "06:00 – 14:00", "Evening": "14:00 – 22:00", "Night": "22:00 – 06:00"}

# ── Gantt type mapping + colors ───────────────────────────────────────────────
PLANNED_TYPE_MAP = {
    "Scheduled Maintenance": "Preventive Maintenance",
    "Safety / 5S Meeting":   "Preventive Maintenance",
    "Product Changeover":    "Changeover / Setup",
    "Tooling Change (PM)":   "Tooling / Calibration",
    "Calibration":           "Tooling / Calibration",
}
GANTT_COLORS = {
    "Running":                BLUE,
    "Preventive Maintenance": "#F39C12",
    "Changeover / Setup":     PURPLE,
    "Tooling / Calibration":  TEAL,
    "Lunch Break":            GRAY,
    "Unplanned Downtime":     RED,
}

MONTH_FULL = ["January","February","March","April","May","June",
              "July","August","September","October","November","December"]

# ── Floor map grid is computed dynamically inside build_floor_map() ───────────
# (uniform card grid — see GRID dict inside the function)

# ── Paths ─────────────────────────────────────────────────────────────────────
SYNTH = Path("data")


# ── Helpers ───────────────────────────────────────────────────────────────────
def machine_oee_target(mid: str) -> float:
    return OEE_TARGET_BY_AREA.get(AREA_MAP.get(mid, "Machining"), 0.85)

def machine_setup_target(mid: str) -> int:
    return SETUP_TARGET_MIN.get(TYPE_MAP.get(mid, "CNC"), 45)

def info_box(text: str) -> None:
    with st.expander("ℹ  How to read this"):
        st.caption(text)

def kpi_badge(oee_v, oee_tgt, area, brand, stp_tgt):
    gap = (oee_v - oee_tgt) * 100
    col = GREEN if gap >= 0 else RED
    st.markdown(
        f'<div style="background:{CARD};padding:5px 14px;border-radius:5px;'
        f'display:inline-flex;align-items:center;border-left:3px solid {ACCENT};">'
        f'<span style="font-size:12px;color:{TEXT};">'
        f'<b style="color:{ACCENT};">OEE Target ({area}):</b> {oee_tgt:.0%}'
        f'&nbsp;&nbsp;|&nbsp;&nbsp;<b style="color:{ACCENT};">Model:</b> {brand}'
        f'&nbsp;&nbsp;|&nbsp;&nbsp;<b style="color:{ACCENT};">Setup Target:</b> {stp_tgt} min'
        f'&nbsp;&nbsp;|&nbsp;&nbsp;Gap: <b style="color:{col};">{gap:+.1f} pp</b>'
        f'</span></div>',
        unsafe_allow_html=True,
    )
    st.markdown("<br>", unsafe_allow_html=True)


# ── Data loading ──────────────────────────────────────────────────────────────
@st.cache_data(show_spinner="Loading data…")
def load_all():
    orders   = pd.read_csv(SYNTH / "Ordenes_Produccion_OEE.csv",
                           parse_dates=["Date","StartDateTime","EndDateTime"])
    orders["Year"] = orders["Date"].dt.year
    events   = pd.read_csv(SYNTH / "Paros_Eventos_OEE.csv",
                           parse_dates=["StartDateTime","EndDateTime"])
    hourly   = pd.read_csv(SYNTH / "Hourly_Snapshots_OEE.csv",
                           parse_dates=["SnapshotTime"])
    scada    = pd.read_csv(SYNTH / "SCADA_Signals_OEE.csv")
    notes    = pd.read_csv(SYNTH / "Operator_Notes_OEE.csv",
                           parse_dates=["NoteTime"])
    worders  = pd.read_csv(SYNTH / "Work_Orders_OEE.csv",
                           parse_dates=["OpenDate","CloseDate"])
    machines = pd.read_csv(SYNTH / "Maquinas_OEE.csv")
    products = pd.read_csv(SYNTH / "Productos_OEE.csv")
    catalog  = pd.read_csv(SYNTH / "Catalogo_Paros_OEE.csv")

    orders = orders.merge(
        machines[["MachineID","VSM","MachineName","MachineType"]], on="MachineID", how="left")
    orders = orders.merge(
        products[["ProductID","PartNumber","ProductName","IdealCycleTime_min"]],
        on="ProductID", how="left")
    events = events.merge(
        catalog[["DowntimeTypeID","Category","TypeName"]], on="DowntimeTypeID", how="left")
    worders = worders.merge(
        events[["DowntimeEventID","TypeName"]].drop_duplicates("DowntimeEventID"),
        on="DowntimeEventID", how="left")
    return orders, events, hourly, scada, notes, worders, machines, products, catalog


orders, events, hourly, scada, notes, worders, machines, products, catalog = load_all()

MACHINES_LIST = sorted(orders["MachineID"].unique())
VSM_MAP  = machines.set_index("MachineID")["VSM"].to_dict()
NAME_MAP = machines.set_index("MachineID")["MachineName"].to_dict()
TYPE_MAP = machines.set_index("MachineID")["MachineType"].to_dict()
AREA_MAP = machines.set_index("MachineID")["Area"].to_dict()


# ── Floor map builder — uniform scoreboard grid ───────────────────────────────
def build_floor_map(oee_summary: pd.DataFrame) -> go.Figure:
    fig = go.Figure()

    # ── Grid constants ────────────────────────────────────────────────────────
    CW, CH = 3.5, 3.8        # card width, card height (uniform for all 35 machines)
    CG, RG = 0.35, 0.45      # horizontal gap between cards, row gap in Assembly
    VG     = 1.8              # VSM separator gap

    # ── VSM column x-starts  (Alpha=5 cols, Beta=4 cols, Gamma=3 cols) ────────
    X_A = 1.2
    X_B = X_A + 5 * (CW + CG) + VG   # 23.25
    X_G = X_B + 4 * (CW + CG) + VG   # 40.45

    def gx(vsm_x, col): return vsm_x + col * (CW + CG)

    # ── Area row y-starts (bottom → top: Assembly → Painting → Machining) ─────
    Y_A1   = 1.0                       # Assembly sub-row 1
    Y_A2   = Y_A1 + CH + RG           # Assembly sub-row 2  (5.25)
    Y_SEP1 = Y_A2 + CH + 0.9          # horizontal separator  (9.95)
    Y_P    = Y_SEP1 + 0.65            # Painting row  (10.60)
    Y_SEP2 = Y_P  + CH + 0.9          # horizontal separator  (15.30)
    Y_M    = Y_SEP2 + 0.65            # Machining row  (15.95)
    Y_TOP  = Y_M  + CH + 2.8          # canvas top for VSM labels  (22.55)
    Y_LBL  = Y_TOP - 0.85             # VSM label y

    # ── Machine grid positions {MachineID: (x, y)} ───────────────────────────
    GRID = {
        # MACHINING (1 row)
        "LINE_01": (gx(X_A, 0), Y_M), "LINE_02": (gx(X_A, 1), Y_M),
        "LINE_09": (gx(X_A, 2), Y_M), "LINE_10": (gx(X_A, 3), Y_M),
        "LINE_11": (gx(X_A, 4), Y_M),
        "LINE_04": (gx(X_B, 0), Y_M), "LINE_03": (gx(X_B, 1), Y_M),
        "LINE_07": (gx(X_B, 2), Y_M), "LINE_12": (gx(X_B, 3), Y_M),
        "LINE_06": (gx(X_G, 0), Y_M), "LINE_05": (gx(X_G, 1), Y_M),
        "LINE_08": (gx(X_G, 2), Y_M),
        # PAINTING (1 row)
        "LINE_13": (gx(X_A, 0), Y_P), "LINE_14": (gx(X_A, 1), Y_P),
        "LINE_15": (gx(X_A, 2), Y_P),
        "LINE_16": (gx(X_B, 0), Y_P), "LINE_17": (gx(X_B, 1), Y_P),
        "LINE_18": (gx(X_G, 0), Y_P), "LINE_19": (gx(X_G, 1), Y_P),
        # ASSEMBLY (2 sub-rows per VSM)
        "LINE_20": (gx(X_A, 0), Y_A2), "LINE_21": (gx(X_A, 1), Y_A2),
        "LINE_22": (gx(X_A, 2), Y_A2), "LINE_23": (gx(X_A, 3), Y_A2),
        "LINE_24": (gx(X_A, 0), Y_A1), "LINE_25": (gx(X_A, 1), Y_A1),
        "LINE_26": (gx(X_A, 2), Y_A1), "LINE_27": (gx(X_A, 3), Y_A1),
        "LINE_28": (gx(X_B, 0), Y_A2), "LINE_29": (gx(X_B, 1), Y_A2),
        "LINE_30": (gx(X_B, 2), Y_A2),
        "LINE_31": (gx(X_B, 0), Y_A1), "LINE_32": (gx(X_B, 1), Y_A1),
        "LINE_33": (gx(X_G, 0), Y_A2), "LINE_34": (gx(X_G, 1), Y_A2),
        "LINE_35": (gx(X_G, 2), Y_A2),
    }

    # ── Band boundary x-coords ────────────────────────────────────────────────
    x_ab  = X_B - VG / 2         # separator Alpha | Beta
    x_bg  = X_G - VG / 2         # separator Beta  | Gamma
    x_r   = X_G + 3 * (CW + CG) - CG + 0.6   # right edge

    # ── Horizontal area bands (very subtle fill) ──────────────────────────────
    area_fills = [
        (Y_A1 - 0.5, Y_SEP1, "rgba(26,188,156,0.04)"),    # Assembly  — teal
        (Y_SEP1,     Y_SEP2, "rgba(155,89,182,0.04)"),    # Painting  — purple
        (Y_SEP2,     Y_TOP,  "rgba(76,155,232,0.04)"),    # Machining — blue
    ]
    for y0, y1, fill in area_fills:
        fig.add_shape(type="rect", x0=-0.8, y0=y0, x1=x_r, y1=y1,
                      fillcolor=fill, line=dict(width=0))

    # ── VSM vertical bands (subtle fill + border) ─────────────────────────────
    vsm_bands = [
        ("VSM  ALPHA", -0.8,   x_ab,  BLUE,  "rgba(76,155,232,0.07)"),
        ("VSM  BETA",   x_ab,  x_bg,  RED,   "rgba(231,76,60,0.07)"),
        ("VSM  GAMMA",  x_bg,  x_r,   GREEN, "rgba(46,204,113,0.07)"),
    ]
    for label, x0, x1, bdr, fill in vsm_bands:
        fig.add_shape(type="rect", x0=x0, y0=Y_A1 - 0.5, x1=x1, y1=Y_TOP,
                      fillcolor=fill, line=dict(color=bdr, width=1.5))
        fig.add_annotation(x=(x0 + x1) / 2, y=Y_LBL, text=f"<b>{label}</b>",
                           showarrow=False, font=dict(size=13, color=bdr), xanchor="center")

    # ── Separator lines ───────────────────────────────────────────────────────
    for sy in [Y_SEP1, Y_SEP2]:
        fig.add_shape(type="line", x0=-0.8, y0=sy, x1=x_r, y1=sy,
                      line=dict(color="rgba(208,216,228,0.45)", width=1.5, dash="dot"))
    for sx in [x_ab, x_bg]:
        fig.add_shape(type="line", x0=sx, y0=Y_A1 - 0.5, x1=sx, y1=Y_TOP,
                      line=dict(color="rgba(208,216,228,0.25)", width=1.0, dash="dot"))

    # ── Area labels (rotated, left margin) ────────────────────────────────────
    asm_cy = (Y_A1 + Y_A2 + CH) / 2     # centre of 2 assembly rows
    for yc, lbl in [(asm_cy, "Assembly"), (Y_P + CH/2, "Painting"), (Y_M + CH/2, "Machining")]:
        fig.add_annotation(x=-2.8, y=yc, text=f"<b>{lbl}</b>",
                           showarrow=False, font=dict(size=11, color=TEXT),
                           textangle=-90, xanchor="center", yanchor="middle")

    # ── Machine cards (all identical CW × CH) ─────────────────────────────────
    oee_idx = oee_summary.set_index("MachineID").to_dict("index")

    for mid, (x, y) in GRID.items():
        cx, cy   = x + CW / 2, y + CH / 2
        m        = oee_idx.get(mid, {})
        oee_v    = m.get("OEE", 0)
        avail    = m.get("Availability", 0)
        perf     = m.get("Performance", 0)
        qual     = m.get("Quality", 0)
        mach_area = AREA_MAP.get(mid, "Machining")
        tgt      = OEE_TARGET_BY_AREA.get(mach_area, 0.80)
        delta    = (oee_v - tgt) * 100
        dname    = DISPLAY_NAME.get(mid, mid)
        b2       = " ".join(MACHINE_BRANDS.get(mid, "").split()[:2])   # 2-word brand

        if oee_v >= 0.80:
            fill_c, bdr_c = "#1A6B3C", GREEN
        elif oee_v >= 0.70:
            fill_c, bdr_c = "#7D4E00", "#F39C12"
        else:
            fill_c, bdr_c = "#7B1A14", RED

        # Card background
        fig.add_shape(type="rect", x0=x, y0=y, x1=x + CW, y1=y + CH,
                      fillcolor=fill_c, line=dict(color=bdr_c, width=2.0))
        # Machine name (top)
        fig.add_annotation(x=cx, y=y + CH * 0.80, text=f"<b>{dname}</b>",
                           showarrow=False, font=dict(size=9, color="white"),
                           xanchor="center", yanchor="middle")
        # OEE % (centre)
        fig.add_annotation(x=cx, y=y + CH * 0.50, text=f"<b>{oee_v:.0%}</b>",
                           showarrow=False, font=dict(size=14, color="white"),
                           xanchor="center", yanchor="middle")
        # Brand short (bottom)
        fig.add_annotation(x=cx, y=y + CH * 0.18, text=b2,
                           showarrow=False, font=dict(size=7, color="rgba(255,255,255,0.65)"),
                           xanchor="center", yanchor="middle")

        # Invisible hover trace
        dsign = "+" if delta >= 0 else ""
        fig.add_trace(go.Scatter(
            x=[cx], y=[cy], mode="markers",
            marker=dict(size=CW * 26, color="rgba(0,0,0,0.01)", symbol="square"),
            name=dname,
            hovertemplate=(
                f"<b>{dname}  ·  {MACHINE_BRANDS.get(mid,'')}</b><br>"
                f"VSM: {VSM_MAP.get(mid,'')}  ·  {TYPE_MAP.get(mid,'')}  ·  {mach_area}<br>"
                "─────────────────────────<br>"
                f"OEE:          <b>{oee_v:.1%}</b><br>"
                f"Target ({mach_area}): {tgt:.0%}  │  Δ <b>{dsign}{delta:.1f} pp</b><br>"
                "─────────────────────────<br>"
                f"Availability: {avail:.1%}<br>"
                f"Performance:  {perf:.1%}<br>"
                f"Quality:      {qual:.1%}<br>"
                "<extra></extra>"
            ),
            showlegend=False,
        ))

    # ── Legend ────────────────────────────────────────────────────────────────
    for lbl, col in [("≥ 80%  (Good)", GREEN),
                     ("70% – 80%  (Monitor)", "#F39C12"),
                     ("< 70%  (Critical)", RED)]:
        fig.add_trace(go.Scatter(x=[None], y=[None], mode="markers",
                                 marker=dict(size=11, color=col, symbol="square"),
                                 name=lbl, showlegend=True))

    fig.update_layout(
        xaxis=dict(range=[-4.5, x_r + 0.5], visible=False),
        yaxis=dict(range=[-0.8, Y_TOP + 0.4], visible=False),
        plot_bgcolor=BG, paper_bgcolor=BG, height=660,
        margin=dict(l=65, r=20, t=15, b=10), font=dict(color=TEXT),
        legend=dict(orientation="h", x=0.5, xanchor="center", y=-0.02, font=dict(size=10)),
    )
    return fig


# ─────────────────────────────────────────────────────────────────────────────
# ML — AVAILABILITY PREDICTION MODELS
# ─────────────────────────────────────────────────────────────────────────────


@st.cache_data(show_spinner="🤖 Training availability models…")
def train_avail_models(_orders, _events, _machines):
    """
    Model A : RandomForest — predicts failure TYPE given machine + context.
    Model B : MTBF estimator — shifts to next failure per machine.
    Underscore prefix avoids Streamlit hashing DataFrames.
    """
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.preprocessing import LabelEncoder
    from sklearn.model_selection import cross_val_score

    REF_DATE = pd.Timestamp("2024-12-31")

    # ── Machine base features (one-hot) ──────────────────────────────────
    mach = _machines[["MachineID","VSM","Area","MachineType","YearInstalled"]].copy()
    mach["machine_age"] = REF_DATE.year - mach["YearInstalled"]
    mach_enc = pd.get_dummies(mach, columns=["VSM","Area","MachineType"]).drop(
        columns=["YearInstalled"], errors="ignore")
    mach_feat_cols = [c for c in mach_enc.columns if c != "MachineID"]

    # ── Unplanned / planned event split ──────────────────────────────────
    unpl = _events[~_events["IsPlanned"]].copy()
    unpl["StartDateTime"] = pd.to_datetime(unpl["StartDateTime"])
    unpl = unpl.sort_values(["MachineID","StartDateTime"]).reset_index(drop=True)

    plan = _events[_events["IsPlanned"]].copy()
    plan["StartDateTime"] = pd.to_datetime(plan["StartDateTime"])

    # ── Daily OEE / Availability aggregation ─────────────────────────────
    ord_daily = _orders.groupby(["MachineID","Date"]).agg(
        oee=("OEE","mean"), avail=("Availability","mean")
    ).reset_index()
    ord_daily["Date"] = pd.to_datetime(ord_daily["Date"])

    # ── Temporal features ─────────────────────────────────────────────────
    unpl["month"] = unpl["StartDateTime"].dt.month
    unpl["q3"]    = unpl["month"].isin([7, 8]).astype(int)
    unpl["dow"]   = unpl["StartDateTime"].dt.dayofweek
    unpl["gap_days"] = (
        unpl.groupby("MachineID")["StartDateTime"]
            .diff().dt.total_seconds().div(86400)
    ).fillna(30.0)

    # ── Days since last PM (vectorised merge_asof) ────────────────────────
    # merge_asof requires the left key to be sorted globally by StartDateTime
    pm_sorted = (
        plan.sort_values("StartDateTime")[["MachineID","StartDateTime"]]
            .rename(columns={"StartDateTime":"pm_dt"})
    )
    left_for_merge = (
        unpl[["MachineID","StartDateTime"]]
            .reset_index()               # preserves original index as column "index"
            .sort_values("StartDateTime")
    )
    tmp = pd.merge_asof(
        left_for_merge,
        pm_sorted,
        left_on="StartDateTime", right_on="pm_dt",
        by="MachineID", direction="backward",
    )
    tmp["days_since_pm"] = (
        tmp["StartDateTime"] - tmp["pm_dt"]
    ).dt.total_seconds().div(86400).fillna(90).clip(0, 120)
    unpl = unpl.merge(
        tmp[["index","days_since_pm"]].rename(columns={"index":"_i"}),
        left_index=True, right_on="_i", how="left"
    ).drop(columns="_i")

    # ── Rolling features — VECTORIZED (replaces O(n²) Python loop) ───────
    # failures_30d: events in prior 30 days per machine (time-based rolling)
    unpl = unpl.sort_values(["MachineID", "StartDateTime"]).reset_index(drop=True)

    def _count_30d(g):
        s = g.set_index("StartDateTime")["MinutesDown"]
        return (s.rolling("30D", closed="left").count()
                  .fillna(0).astype(int)
                  .reset_index(drop=True))

    unpl["failures_30d"] = (
        unpl.groupby("MachineID", group_keys=False)
            .apply(_count_30d, include_groups=False)
            .reset_index(drop=True)
    )

    # avg_oee_7d / avg_avail_7d: 7-day rolling from daily OEE table
    ord_roll = (
        ord_daily.sort_values(["MachineID", "Date"])
                 .set_index("Date")
                 .groupby("MachineID")[["oee","avail"]]
                 .rolling("7D", closed="left")
                 .mean()
                 .reset_index()
                 .rename(columns={"oee":"oee_7d", "avail":"avail_7d",
                                  "Date":"_date"})
    )
    unpl["_date"] = unpl["StartDateTime"].dt.normalize()
    unpl = (unpl.merge(ord_roll[["MachineID","_date","oee_7d","avail_7d"]],
                       on=["MachineID","_date"], how="left")
                .drop(columns="_date"))
    unpl["avg_oee_7d"]   = unpl["oee_7d"].fillna(0.70)
    unpl["avg_avail_7d"] = unpl["avail_7d"].fillna(0.80)
    unpl = unpl.drop(columns=["oee_7d","avail_7d"], errors="ignore")

    # ── Merge machine features ────────────────────────────────────────────
    unpl = unpl.merge(mach_enc, on="MachineID", how="left")

    FEAT_COLS = (["month","q3","dow","gap_days","days_since_pm",
                  "failures_30d","avg_oee_7d","avg_avail_7d","MinutesDown"]
                 + mach_feat_cols)

    X  = unpl[FEAT_COLS].fillna(0)
    le = LabelEncoder()
    y  = le.fit_transform(unpl["TypeName"].fillna("Unknown"))

    # ── Model A : RandomForest (100 trees — sufficient for dashboard) ─────
    clf = RandomForestClassifier(
        n_estimators=100, max_depth=10,
        random_state=42, n_jobs=-1, class_weight="balanced",
        min_samples_leaf=5,
    )
    clf.fit(X, y)
    # Training accuracy (OOB would need oob_score=True; skip CV to save time)
    cv_acc = float((clf.predict(X) == y).mean())

    # ── Model B : MTBF + MTTR per machine (recency-weighted) ────────────
    # Only count significant failures (>= 60 min) as "breakdowns".
    # Micro-stops (< 60 min) belong to Performance loss, not Availability.
    BREAKDOWN_MIN  = 60
    HALF_LIFE_DAYS = 180          # weight halves every 6 months
    _lambda        = np.log(2) / HALF_LIFE_DAYS   # decay rate

    unpl_bd = unpl[unpl["MinutesDown"] >= BREAKDOWN_MIN].copy()

    mtbf_rows = []
    for mid in unpl["MachineID"].unique():
        mev = unpl_bd[unpl_bd["MachineID"] == mid].sort_values("StartDateTime")
        if len(mev) < 3:
            continue

        # ── Inter-failure gaps (in shifts) ───────────────────────────
        gaps_sh   = mev["StartDateTime"].diff().dt.total_seconds().dropna().div(3600 * 8)
        gap_dates = mev["StartDateTime"].iloc[1:]   # date that ENDED each gap

        # ── Exponential decay weights (newer gaps → higher weight) ───
        days_ago_gap = (REF_DATE - gap_dates).dt.total_seconds().div(86400).values
        w_gap        = np.exp(-_lambda * days_ago_gap)
        w_gap        = w_gap / w_gap.sum()           # normalise

        mtbf_sh  = float(np.dot(gaps_sh.values, w_gap))   # weighted MTBF
        mtbf_std = float(gaps_sh.std())                    # unweighted std (sample size)

        # ── Weighted MTTR (newer repairs → higher weight) ────────────
        days_ago_ev = (REF_DATE - mev["StartDateTime"]).dt.total_seconds().div(86400).values
        w_ev        = np.exp(-_lambda * days_ago_ev)
        w_ev        = w_ev / w_ev.sum()
        mttr_min    = float(np.dot(mev["MinutesDown"].values, w_ev))

        # ── Effective sample size (how many recent events truly count)
        # ESS = (Σw)² / Σw² — tells us if estimate is based on 3 events or 300
        w_raw = np.exp(-_lambda * days_ago_ev)
        ess   = int(round((w_raw.sum() ** 2) / (w_raw ** 2).sum()))

        last_ev  = mev["StartDateTime"].max()
        since_sh = max((REF_DATE - last_ev).total_seconds() / (3600 * 8), 0.0)
        risk     = min(since_sh / max(mtbf_sh, 0.5), 3.0)
        mtbf_h   = mtbf_sh * 8
        mttr_h   = mttr_min / 60
        avail_th = mtbf_h / (mtbf_h + mttr_h) if (mtbf_h + mttr_h) > 0 else 1.0

        mtbf_rows.append({
            "MachineID":          mid,
            "MTBF_shifts":        round(mtbf_sh, 1),
            "MTBF_std":           round(mtbf_std, 1),
            "MTTR_min":           round(mttr_min, 1),
            "Avail_theoretical":  round(avail_th, 4),
            "shifts_since_last":  round(since_sh, 1),
            "risk_ratio":         round(risk, 3),
            "n_failures":         len(mev),
            "eff_sample":         ess,
            "last_failure":       last_ev,
        })
    mtbf_df = pd.DataFrame(mtbf_rows)

    return clf, FEAT_COLS, le, cv_acc, mtbf_df, unpl, mach_enc, mach_feat_cols


# ─────────────────────────────────────────────────────────────────────────────
# ML — PERFORMANCE PREDICTION MODELS
# ─────────────────────────────────────────────────────────────────────────────

@st.cache_data(show_spinner="⚡ Training performance models…")
def train_perf_models(_orders, _machines):
    """
    Model C : RandomForest regressor — predicts Performance per (machine, shift, DOW).
    Model D : Weekly production forecast — expected units vs planned units.
    """
    from sklearn.ensemble import RandomForestRegressor

    REF_DATE  = pd.Timestamp("2024-12-31")
    SHIFT_MAP = {"Morning": 0, "Evening": 1, "Night": 2}

    df = _orders.copy()
    df["Date"]  = pd.to_datetime(df["Date"])
    df["dow"]   = df["Date"].dt.dayofweek          # 0=Mon … 6=Sun
    df["month"] = df["Date"].dt.month
    df["is_q3"] = df["month"].isin([7, 8]).astype(int)
    df["is_monday"] = (df["dow"] == 0).astype(int)
    df["is_friday"]  = (df["dow"] == 4).astype(int)
    df["shift_code"] = df["Shift"].map(SHIFT_MAP)

    # Shift one-hot
    shift_dummies    = pd.get_dummies(df["Shift"], prefix="shift")
    shift_feat_cols  = list(shift_dummies.columns)
    df = pd.concat([df, shift_dummies], axis=1)

    # Machine features (VSM + Area + Type + age)
    mach = _machines[["MachineID","VSM","Area","MachineType","YearInstalled"]].copy()
    mach["machine_age"] = REF_DATE.year - mach["YearInstalled"]
    mach_enc = pd.get_dummies(mach, columns=["VSM","Area","MachineType"]).drop(
        columns=["YearInstalled"], errors="ignore")
    mach_feat_cols = [c for c in mach_enc.columns if c != "MachineID"]
    df = df.merge(mach_enc, on="MachineID", how="left")

    # Product one-hot (top 15 + "Other")
    top_prods = df["ProductID"].value_counts().head(15).index
    df["prod_grp"] = df["ProductID"].where(df["ProductID"].isin(top_prods), "Other")
    prod_dummies   = pd.get_dummies(df["prod_grp"], prefix="prod")
    prod_feat_cols = list(prod_dummies.columns)
    df = pd.concat([df, prod_dummies], axis=1)

    FEAT_COLS = (["dow","month","is_q3","is_monday","is_friday","shift_code"]
                 + shift_feat_cols + mach_feat_cols + prod_feat_cols)

    X = df[FEAT_COLS].fillna(0)
    y = df["Performance"].values

    reg = RandomForestRegressor(
        n_estimators=100, max_depth=10,
        random_state=42, n_jobs=-1, min_samples_leaf=5,
    )
    reg.fit(X, y)
    train_r2 = float(reg.score(X, y))

    # Baseline: historical mean Performance per (MachineID, Shift, DOW)
    baseline = (
        df.groupby(["MachineID","Shift","dow"])["Performance"]
          .mean().reset_index()
          .rename(columns={"Performance": "hist_perf"})
    )

    # Average PlannedQty per shift per machine (used by weekly forecast)
    avg_planned = (
        df.groupby(["MachineID","Shift"])["PlannedQty"]
          .mean().reset_index()
          .rename(columns={"PlannedQty": "avg_planned"})
    )

    return (reg, FEAT_COLS, train_r2,
            mach_enc, mach_feat_cols, shift_feat_cols, prod_feat_cols,
            baseline, avg_planned, df)


@st.cache_data(show_spinner="⭐ Training quality models…")
def train_qual_models(_orders, _machines):
    from sklearn.ensemble import RandomForestRegressor

    REF_DATE  = pd.Timestamp("2024-12-31")
    SHIFT_MAP = {"Morning": 0, "Evening": 1, "Night": 2}

    df = _orders.copy()
    df["Date"]        = pd.to_datetime(df["Date"])
    df["dow"]         = df["Date"].dt.dayofweek
    df["month"]       = df["Date"].dt.month
    df["is_night"]    = (df["Shift"] == "Night").astype(int)
    df["is_monday"]   = (df["dow"] == 0).astype(int)
    df["shift_code"]  = df["Shift"].map(SHIFT_MAP)
    df["defect_rate"] = df["ScrapQty"] / df["ActualQty"].replace(0, pd.NA)
    df = df.dropna(subset=["defect_rate"])

    shift_dummies   = pd.get_dummies(df["Shift"], prefix="shift")
    shift_feat_cols = list(shift_dummies.columns)
    df = pd.concat([df, shift_dummies], axis=1)

    mach = _machines[["MachineID","VSM","Area","MachineType","YearInstalled"]].copy()
    mach["machine_age"] = REF_DATE.year - mach["YearInstalled"]
    mach_enc = pd.get_dummies(mach, columns=["VSM","Area","MachineType"]).drop(
        columns=["YearInstalled"], errors="ignore")
    mach_feat_cols = [c for c in mach_enc.columns if c != "MachineID"]
    df = df.merge(mach_enc, on="MachineID", how="left")

    top_prods      = df["ProductID"].value_counts().head(15).index
    df["prod_grp"] = df["ProductID"].where(df["ProductID"].isin(top_prods), "Other")
    prod_dummies   = pd.get_dummies(df["prod_grp"], prefix="prod")
    prod_feat_cols = list(prod_dummies.columns)
    df = pd.concat([df, prod_dummies], axis=1)

    FEAT_COLS = (["dow","month","is_night","is_monday","shift_code"]
                 + shift_feat_cols + mach_feat_cols + prod_feat_cols)

    X = df[FEAT_COLS].fillna(0)
    y = df["defect_rate"].values

    reg = RandomForestRegressor(
        n_estimators=100, max_depth=10,
        random_state=42, n_jobs=-1, min_samples_leaf=5,
    )
    reg.fit(X, y)
    train_r2 = float(reg.score(X, y))

    # Per-machine FPY summary
    mach_fpy = (
        df.groupby("MachineID")
          .agg(
              fpy        =("Quality",     "mean"),
              scrap_units=("ScrapQty",    "sum"),
              actual_units=("ActualQty",  "sum"),
              shifts     =("OrderID",     "count"),
          )
          .assign(defect_rate=lambda d: d["scrap_units"] / d["actual_units"])
          .reset_index()
    )

    # Per-machine × shift FPY baseline
    shift_fpy = (
        df.groupby(["MachineID","Shift"])
          .agg(fpy=("Quality","mean"), scrap=("ScrapQty","sum"))
          .reset_index()
    )

    # Per-machine × product defect rate
    prod_fpy = (
        df.groupby(["MachineID","ProductID"])
          .agg(defect_rate=("defect_rate","mean"),
               scrap=("ScrapQty","sum"),
               n=("OrderID","count"))
          .reset_index()
    )

    return (reg, FEAT_COLS, train_r2,
            mach_enc, mach_feat_cols, shift_feat_cols, prod_feat_cols,
            mach_fpy, shift_fpy, prod_fpy, df)


# ─────────────────────────────────────────────────────────────────────────────
# SIDEBAR
# ─────────────────────────────────────────────────────────────────────────────
with st.sidebar:
    # ── Header ───────────────────────────────────────────────────────────────
    st.markdown(
        f'<div style="padding:2px 0 12px;border-bottom:1px solid rgba(255,255,255,0.08);">'
        f'<div style="font-size:17px;font-weight:700;color:{ACCENT};">⚙ OEE Dashboard</div>'
        f'<div style="font-size:11px;color:{TEXT};opacity:0.5;margin-top:1px;'
        f'letter-spacing:0.3px;">Planta Monterrey</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    # ── Machine selector ─────────────────────────────────────────────────────
    st.markdown(
        '<div style="font-size:10px;text-transform:uppercase;letter-spacing:0.8px;'
        f'color:{TEXT};opacity:0.45;margin:10px 0 2px;">Machine</div>',
        unsafe_allow_html=True,
    )
    machine_id = st.selectbox(
        "Machine", MACHINES_LIST,
        format_func=lambda x: (
            f"{DISPLAY_NAME.get(x,x)}"
            f"  ·  {AREA_MAP.get(x,'')[:4]}"
            f"  ·  {MACHINE_BRANDS.get(x,'')[:14]}"
        ),
        label_visibility="collapsed",
    )
    disp_name = DISPLAY_NAME.get(machine_id, machine_id)
    vsm       = VSM_MAP.get(machine_id, "")
    mtype     = TYPE_MAP.get(machine_id, "CNC")
    area      = AREA_MAP.get(machine_id, "Machining")
    oee_tgt   = machine_oee_target(machine_id)
    stp_tgt   = machine_setup_target(machine_id)
    brand     = MACHINE_BRANDS.get(machine_id, "")

    # ── Machine info card (replaces the 7-line block at the bottom) ──────────
    _vc = VSM_COLOR.get(vsm, ACCENT)
    st.markdown(
        f'<div style="background:{CARD};border-radius:7px;padding:8px 10px;'
        f'border-left:3px solid {_vc};margin:4px 0 12px 0;">'
        f'<div style="font-size:11px;font-weight:600;color:white;">'
        f'{disp_name}&nbsp;<span style="opacity:0.55;font-weight:400;">·&nbsp;{brand}</span></div>'
        f'<div style="font-size:10px;color:{TEXT};opacity:0.7;margin:2px 0;">'
        f'<span style="color:{_vc};font-weight:600;">VSM {vsm}</span>'
        f'&nbsp;·&nbsp;{area}&nbsp;·&nbsp;{mtype}</div>'
        f'<div style="margin-top:6px;display:flex;gap:5px;flex-wrap:wrap;">'
        f'<span style="background:rgba(244,167,42,0.12);border:1px solid {ACCENT};'
        f'border-radius:4px;padding:1px 7px;font-size:10px;color:{ACCENT};">'
        f'🎯&nbsp;Target&nbsp;{oee_tgt:.0%}</span>'
        f'<span style="background:rgba(208,216,228,0.06);'
        f'border:1px solid rgba(208,216,228,0.18);border-radius:4px;'
        f'padding:1px 7px;font-size:10px;color:{TEXT};">'
        f'⏱&nbsp;Setup&nbsp;{stp_tgt}&nbsp;min</span>'
        f'</div></div>',
        unsafe_allow_html=True,
    )

    # ── Operational Period ───────────────────────────────────────────────────
    st.markdown(
        '<div style="font-size:10px;text-transform:uppercase;letter-spacing:0.8px;'
        f'color:{TEXT};opacity:0.45;margin-bottom:4px;">Period</div>',
        unsafe_allow_html=True,
    )
    period_type = st.radio(
        "Granularity", ["Shift", "Day", "Month", "Year"],
        horizontal=True, label_visibility="collapsed",
    )

    machine_dates = sorted(
        orders[orders["MachineID"] == machine_id]["Date"].dt.date.unique(), reverse=True
    )

    if period_type == "Shift":
        _dc, _sc = st.columns([3, 2])
        with _dc:
            selected_date = st.date_input(
                "Date", value=machine_dates[0],
                min_value=machine_dates[-1], max_value=machine_dates[0],
                label_visibility="collapsed",
            )
        with _sc:
            selected_shift = st.selectbox(
                "Shift", ["Morning", "Evening", "Night"],
                label_visibility="collapsed",
            )
        selected_year_op, selected_month_op = None, None

    elif period_type == "Day":
        selected_date = st.date_input(
            "Date", value=machine_dates[0],
            min_value=machine_dates[-1], max_value=machine_dates[0],
        )
        selected_shift = None
        selected_year_op, selected_month_op = None, None

    elif period_type == "Month":
        _yc, _mc = st.columns(2)
        with _yc:
            selected_year_op  = st.selectbox("Year", [2024, 2023, 2022],
                                             label_visibility="collapsed")
        with _mc:
            selected_month_op = st.selectbox(
                "Month", range(1, 13),
                format_func=lambda m: MONTH_FULL[m - 1][:3],
                label_visibility="collapsed",
            )
        selected_date, selected_shift = None, None

    else:  # Year
        selected_year_op = st.selectbox("Year", [2024, 2023, 2022])
        selected_date, selected_shift, selected_month_op = None, None, None

    # ── Historical Years ─────────────────────────────────────────────────────
    st.markdown(
        '<div style="font-size:10px;text-transform:uppercase;letter-spacing:0.8px;'
        f'color:{TEXT};opacity:0.45;margin:10px 0 4px;">Historical Years</div>',
        unsafe_allow_html=True,
    )
    hist_years = st.multiselect(
        "Years", [2022, 2023, 2024], default=[2022, 2023, 2024],
        label_visibility="collapsed",
    )


# ─────────────────────────────────────────────────────────────────────────────
# PERIOD DATA FILTERING
# ─────────────────────────────────────────────────────────────────────────────
if period_type == "Shift":
    cur = orders[(orders["MachineID"] == machine_id) &
                 (orders["Date"].dt.date == selected_date) &
                 (orders["Shift"] == selected_shift)]
    period_label = f"{selected_shift} Shift · {selected_date}"
elif period_type == "Day":
    cur = orders[(orders["MachineID"] == machine_id) &
                 (orders["Date"].dt.date == selected_date)]
    period_label = f"Full Day · {selected_date}"
elif period_type == "Month":
    cur = orders[(orders["MachineID"] == machine_id) &
                 (orders["Date"].dt.year == selected_year_op) &
                 (orders["Date"].dt.month == selected_month_op)]
    period_label = f"{MONTH_FULL[selected_month_op-1]} {selected_year_op}"
else:
    cur = orders[(orders["MachineID"] == machine_id) &
                 (orders["Date"].dt.year == selected_year_op)]
    period_label = f"Year {selected_year_op}"

has_data = len(cur) > 0
row      = cur.iloc[0] if (has_data and period_type == "Shift") else None
order_id = row["OrderID"] if row is not None else None

if has_data:
    oee_v   = float(cur["OEE"].mean())
    avail_v = float(cur["Availability"].mean())
    perf_v  = float(cur["Performance"].mean())
    qual_v  = float(cur["Quality"].mean())
    good_v  = int(cur["GoodQty"].sum())
    scrap_v = int(cur["ScrapQty"].sum())
    total_v = good_v + scrap_v
    scrap_r = scrap_v / total_v if total_v > 0 else 0
    planned_v = int(cur["PlannedQty"].sum())
    oee_gap   = (oee_v - oee_tgt) * 100


# ─────────────────────────────────────────────────────────────────────────────
# TABS — ROW 1: MONITOR
# ─────────────────────────────────────────────────────────────────────────────
st.markdown(
    f'<div style="font-size:9px;font-weight:700;letter-spacing:1.4px;'
    f'text-transform:uppercase;color:{TEXT};opacity:0.35;'
    f'padding:0 2px 4px;">Monitor</div>',
    unsafe_allow_html=True,
)
tab_floor, tab_live, tab_hist = st.tabs([
    "📊 Overview", "📡 Operations", "📅 History"
])

# ─────────────────────────────────────────────────────────────────────────────
# TABS — ROW 2: AI INTELLIGENCE
# ─────────────────────────────────────────────────────────────────────────────
st.markdown(
    f'<div style="font-size:9px;font-weight:700;letter-spacing:1.4px;'
    f'text-transform:uppercase;color:{ACCENT};opacity:0.6;'
    f'padding:12px 2px 4px;">AI Intelligence</div>',
    unsafe_allow_html=True,
)
tab_pred, tab_perf, tab_qual = st.tabs([
    "🤖 AI · Availability", "⚡ AI · Performance", "⭐ AI · Quality"
])


# ═════════════════════════════════════════════════════════════════════════════
# TAB 0 — VSM PLANT FLOOR
# ═════════════════════════════════════════════════════════════════════════════
with tab_floor:
    latest_date   = orders["Date"].max()
    cutoff_date   = latest_date - pd.Timedelta(days=30)
    recent_orders = orders[orders["Date"] >= cutoff_date]
    oee_summary   = (
        recent_orders.groupby("MachineID")
        .agg(OEE=("OEE","mean"), Availability=("Availability","mean"),
             Performance=("Performance","mean"), Quality=("Quality","mean"))
        .reset_index()
    )

    st.markdown(
        f'<div style="background:{CARD};padding:5px 14px;border-radius:5px;'
        f'border-left:3px solid {ACCENT};display:inline-block;">'
        f'<span style="font-size:12px;color:{TEXT};">'
        f'OEE — 30-day rolling average &nbsp;·&nbsp; '
        f'Targets: &nbsp;'
        f'Machining <b style="color:{BLUE};">{OEE_TARGET_BY_AREA["Machining"]:.0%}</b>'
        f'&nbsp;|&nbsp;'
        f'Painting <b style="color:{PURPLE};">{OEE_TARGET_BY_AREA["Painting"]:.0%}</b>'
        f'&nbsp;|&nbsp;'
        f'Assembly <b style="color:{TEAL};">{OEE_TARGET_BY_AREA["Assembly"]:.0%}</b>'
        f'</span></div>',
        unsafe_allow_html=True,
    )
    st.markdown("<br>", unsafe_allow_html=True)

    st.plotly_chart(build_floor_map(oee_summary), use_container_width=True)

    info_box(
        "Scoreboard layout — 35 machines, 3 production areas, 3 VSMs. "
        "All cards are the same size. "
        "Rows (bottom → top): Assembly · Painting · Machining. "
        "Columns (left → right): VSM Alpha · VSM Beta · VSM Gamma. "
        "Color = OEE semaphore: Green ≥ 80% · Orange 70–80% (monitor) · Red < 70% (critical). "
        "Hover any card for the full A × P × Q breakdown + delta to target. "
        "Data: last 30 calendar days, all shifts averaged."
    )

    st.divider()
    st.markdown("**Last 30 Days — All Machines**")
    tbl = oee_summary.copy()
    tbl["Display"]    = tbl["MachineID"].map(DISPLAY_NAME)
    tbl["VSM"]        = tbl["MachineID"].map(VSM_MAP)
    tbl["Technology"] = tbl["MachineID"].map(TYPE_MAP)
    tbl["Model"]      = tbl["MachineID"].map(MACHINE_BRANDS)
    tbl["Target"]     = tbl["MachineID"].apply(machine_oee_target).apply(lambda v: f"{v:.0%}")
    tbl["Gap"]        = tbl.apply(
        lambda r: f"{(r['OEE'] - machine_oee_target(r['MachineID']))*100:+.1f} pp", axis=1)
    for c in ["OEE","Availability","Performance","Quality"]:
        tbl[c] = tbl[c].apply(lambda v: f"{v:.1%}")
    tbl = tbl[["Display","VSM","Technology","Model","OEE","Availability","Performance","Quality","Target","Gap"]]
    tbl.columns = ["Machine","VSM","Technology","Model","OEE","Avail","Perf","Qual","Target","Gap"]
    st.dataframe(tbl.set_index("Machine"), use_container_width=True)


# ═════════════════════════════════════════════════════════════════════════════
# TAB 1 — OPERATIONAL VIEW  (period-aware)
# ═════════════════════════════════════════════════════════════════════════════
with tab_live:

    if not has_data:
        st.warning(f"No data for **{disp_name}** — {period_label}. Try a different period.")
        st.stop()

    # ── Target badge ──────────────────────────────────────────────────────────
    kpi_badge(oee_v, oee_tgt, area, brand, stp_tgt)

    # ── Period header ─────────────────────────────────────────────────────────
    st.subheader(f"{disp_name}  ·  {brand}  |  VSM {vsm}  ·  {period_label}")

    # ── KPI metrics (universal across all periods) ────────────────────────────
    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric("OEE",          f"{oee_v:.1%}",   f"{oee_gap:+.1f} pp vs {oee_tgt:.0%}")
    k2.metric("Availability", f"{avail_v:.1%}",  f"{(avail_v-0.90)*100:+.1f} pp vs 90%")
    k3.metric("Performance",  f"{perf_v:.1%}",   f"{(perf_v-0.90)*100:+.1f} pp vs 90%")
    k4.metric("Quality",      f"{qual_v:.1%}",   f"{(qual_v-0.99)*100:+.1f} pp vs 99%")
    k5.metric("Good Parts",   f"{good_v:,}",     f"Target: {planned_v:,}")
    k6.metric("Scrap Parts",  f"{scrap_v:,}",    f"Rate: {scrap_r:.1%}")

    st.divider()

    # ═══════════════════════════════════════════════════════════════════
    # SHIFT VIEW
    # ═══════════════════════════════════════════════════════════════════
    if period_type == "Shift":
        col_left, col_right = st.columns([2.5, 1], gap="medium")
        start_h   = SHIFT_START_HOUR[selected_shift]
        tick_vals = list(range(1, 9))
        tick_lbls = [f"{(start_h + h - 1) % 24:02d}:00" for h in range(1, 9)]

        with col_left:
            # OEE intra-shift trend (hourly data only for Machining machines)
            oh = hourly[hourly["OrderID"] == order_id].sort_values("Hour") if area == "Machining" else pd.DataFrame()
            oe = events[events["OrderID"] == order_id].sort_values("StartDateTime")

            fig_trend = go.Figure()
            if len(oh) > 0:
                fig_trend.add_trace(go.Scatter(
                    x=oh["Hour"], y=(oh["Cumulative_OEE"]*100).round(1),
                    mode="lines+markers", name="OEE",
                    line=dict(color=ACCENT, width=2.5),
                    marker=dict(size=6, color=ACCENT),
                    fill="tozeroy", fillcolor="rgba(244,167,42,0.08)",
                ))
            fig_trend.add_hline(
                y=oee_tgt*100,
                line=dict(color=TEXT, dash="dash", width=1.2),
                annotation_text=f"Target {oee_tgt:.0%} ({area})",
                annotation_font_color=TEXT, annotation_position="right",
            )
            for ann_idx, (_, evt) in enumerate(oe.iterrows()):
                try:
                    delta_hrs = (evt["StartDateTime"] - row["StartDateTime"]).total_seconds() / 3600
                    h_num     = max(1, min(8, int(delta_hrs)+1))
                    ann_color = RED if not evt["IsPlanned"] else "#F39C12"
                    ann_y     = max(15, oee_v*100-28) if ann_idx%2==0 else min(95, oee_v*100+18)
                    ay_val    = -55 if ann_idx%2==0 else 55
                    fig_trend.add_annotation(
                        x=h_num, y=ann_y,
                        text=f"{evt['StartDateTime'].strftime('%H:%M')} {str(evt['TypeName'])[:18]}",
                        showarrow=True, arrowhead=2, arrowcolor=ann_color,
                        font=dict(size=8, color=TEXT), bgcolor=CARD,
                        bordercolor=ann_color, borderwidth=1, ay=ay_val, ax=0,
                    )
                except Exception:
                    pass
            fig_trend.update_layout(
                title=dict(text=f"OEE Trend — {disp_name}  ·  {selected_shift} Shift  ·  {selected_date}",
                           font=dict(size=13)),
                xaxis=dict(title="Shift Time", tickvals=tick_vals, ticktext=tick_lbls),
                yaxis=dict(title="OEE (%)", range=[0,105], ticksuffix="%"),
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                height=280, margin=dict(l=50, r=120, t=50, b=40), showlegend=False,
            )
            st.plotly_chart(fig_trend, use_container_width=True)
            info_box(
                "Cumulative OEE builds hour-by-hour as the shift progresses. "
                "A downward step means a downtime event occurred in that hour. "
                "Orange annotations = planned stops (PM, setup). Red = unplanned failures. "
                "The dashed line is the technology target. A shift that ends below target "
                "should trigger a root-cause entry in the Operator Notes."
            )

            # Gantt
            st.markdown("**Shift Timeline**")
            shift_start_dt = pd.Timestamp(row["StartDateTime"])
            op_min = round(float(row.get("OperatingTime_min", 0)), 0)
            tl_rows = [dict(Label="Status", Start=row["StartDateTime"],
                            Finish=row["EndDateTime"], Type="Running",
                            Detail="Machine running — producing parts",
                            Duration=f"{int(op_min)} min operating")]
            lunch_start = shift_start_dt + pd.Timedelta(hours=4)
            tl_rows.append(dict(Label="Status", Start=lunch_start,
                                Finish=lunch_start + pd.Timedelta(minutes=30),
                                Type="Lunch Break", Detail="Lunch break",
                                Duration="30 min"))
            for _, evt in oe.iterrows():
                type_name = str(evt.get("TypeName", ""))
                gt  = PLANNED_TYPE_MAP.get(type_name, "Preventive Maintenance") \
                      if evt["IsPlanned"] else "Unplanned Downtime"
                dur = int(round(float(evt.get("MinutesDown", 0))))
                tl_rows.append(dict(
                    Label="Status", Start=evt["StartDateTime"],
                    Finish=evt["EndDateTime"], Type=gt,
                    Detail=type_name,
                    Duration=f"{dur} min",
                ))
            tl_df   = pd.DataFrame(tl_rows)
            present = [c for c in GANTT_COLORS if c in tl_df["Type"].values]
            fig_tl  = px.timeline(tl_df, x_start="Start", x_end="Finish", y="Label",
                                  color="Type", color_discrete_map=GANTT_COLORS,
                                  category_orders={"Type": present}, height=130)
            # Hover: per-trace customdata so each bar shows its OWN detail
            _hover_tmpl = (
                "<b>%{customdata[0]}</b><br>"
                "%{base|%H:%M} → %{x|%H:%M}  ·  %{customdata[1]}"
                "<extra></extra>"
            )
            for _trace in fig_tl.data:
                _mask = tl_df["Type"] == _trace.name
                _trace.customdata = tl_df[_mask][["Detail", "Duration"]].values
                _trace.hovertemplate = _hover_tmpl
            fig_tl.update_layout(
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT, size=10),
                margin=dict(l=50, r=20, t=5, b=62), showlegend=True,
                legend=dict(orientation="h", y=-0.72, x=0.5, xanchor="center",
                            font=dict(size=9), title_text=""),
                xaxis=dict(showgrid=False), yaxis=dict(showticklabels=False, title=""),
            )
            fig_tl.update_yaxes(autorange="reversed")
            st.plotly_chart(fig_tl, use_container_width=True)
            info_box(
                "Horizontal timeline of the full shift. Blue = machine running and producing. "
                "Orange = Preventive Maintenance (planned). Purple = Changeover/Setup (planned). "
                "Teal = Tooling or Calibration stop. Gray = Lunch break (fixed 30 min at hour 4). "
                "Red = Unplanned failure. Hover each segment for start time and duration."
            )

            # Scrap + Microstops
            ca, cb = st.columns(2)
            with ca:
                if len(oh) > 0:
                    cum_total = oh["Cumulative_GoodQty"] + oh["Cumulative_ScrapQty"]
                    scrap_pct = (oh["Cumulative_ScrapQty"] / cum_total.replace(0,1) * 100).round(2)
                    max_sc    = max(float(scrap_pct.max())*1.4, 0.5)
                    fig_sc    = go.Figure()
                    fig_sc.add_trace(go.Scatter(
                        x=oh["Hour"], y=scrap_pct, name="Actual",
                        mode="lines+markers", line=dict(color=RED, width=2), marker=dict(size=5),
                        fill="tozeroy", fillcolor="rgba(231,76,60,0.08)",
                    ))
                    fig_sc.add_hline(y=(1-qual_v)*100, line=dict(color=ACCENT, dash="dash", width=1),
                                     annotation_text="Target", annotation_font_color=TEXT)
                    fig_sc.update_layout(
                        title="Scrap Rate", height=220,
                        xaxis=dict(title="Time", tickvals=tick_vals, ticktext=tick_lbls, tickangle=-30),
                        yaxis=dict(title="%", ticksuffix="%", range=[0, max_sc]),
                        plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT, size=10),
                        margin=dict(l=50, r=15, t=40, b=55), showlegend=False,
                    )
                    st.plotly_chart(fig_sc, use_container_width=True)
                    info_box(
                        "Cumulative scrap rate as the shift progresses. Calculated as: "
                        "Scrap Parts / Total Parts Produced × 100. "
                        "The dashed orange line is the Quality target (1 − Quality rate). "
                        "Rising trend late in the shift may indicate tool wear or operator fatigue."
                    )
            with cb:
                if len(oh) > 0:
                    fig_ms = go.Figure(go.Bar(x=oh["Hour"], y=oh["MicrostopCount"],
                                             marker_color=BLUE))
                    fig_ms.update_layout(
                        title="Microstops (Count)", height=220,
                        xaxis=dict(title="Time", tickvals=tick_vals, ticktext=tick_lbls, tickangle=-30),
                        yaxis=dict(title="Count"),
                        plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT, size=10),
                        margin=dict(l=50, r=15, t=40, b=55),
                    )
                    st.plotly_chart(fig_ms, use_container_width=True)
                    info_box(
                        "Microstops: brief interruptions < 5 minutes captured by the PLC counter. "
                        "They are not logged as formal downtime events but accumulate significant "
                        "Performance loss. High microstop hours (2–3) often indicate jig/fixture "
                        "issues, chip accumulation, or coolant delivery problems."
                    )

            # SCADA / Process readouts
            lbl_area = {"Machining": "SCADA Readouts", "Painting": "Process Readouts",
                        "Assembly": "Station Readouts"}.get(area, "Readouts")
            st.markdown(f"**{lbl_area}**")
            sc_row = scada[scada["OrderID"] == order_id]
            if len(sc_row) > 0:
                s = sc_row.iloc[0]
                slabels = SCADA_LABELS.get(mtype, SCADA_LABELS["CNC"])
                scada_raw = [
                    f"{int(s['SpindleSpeed_rpm']):,} {slabels[0][1]}",
                    f"{s['FeedRate_mm_min']:.0f} {slabels[1][1]}",
                    f"{s['CuttingForce_N']:.0f} {slabels[2][1]}",
                    f"{s['Vibration_mm_s']:.2f} {slabels[3][1]}",
                    f"{s['CoolantTemp_C']:.1f} {slabels[4][1]}",
                    f"{s['HydraulicPress_bar']:.0f} {slabels[5][1]}",
                    f"{s['AirPressure_bar']:.2f} {slabels[6][1]}",
                    f"{s['PowerConsump_kW']:.0f} {slabels[7][1]}",
                ]
                items = [(slabels[i][0], scada_raw[i]) for i in range(8)]
                cards = "".join(
                    f'<div style="background:{CARD};padding:10px 8px;border-radius:6px;text-align:center;">'
                    f'<div style="font-size:10px;color:{TEXT};opacity:0.65;white-space:nowrap;">{lbl}</div>'
                    f'<div style="font-size:16px;font-weight:600;color:{TEXT};margin-top:3px;'
                    f'white-space:nowrap;">{val}</div></div>'
                    for lbl, val in items
                )
                st.markdown(
                    f'<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:6px;">{cards}</div>',
                    unsafe_allow_html=True,
                )
            else:
                st.caption("No SCADA data for this shift.")

        with col_right:
            ct_min   = row["IdealCycleTime_min"]
            parts_hr = int(60/ct_min) if ct_min > 0 else 0
            st.markdown("#### Shift Context")
            st.markdown(f"""
| | |
|---|---|
| **Shift** | {selected_shift} |
| **Time** | {SHIFT_TIMES[selected_shift]} |
| **Machine** | {disp_name} |
| **Model** | {brand} |
| **VSM** | {vsm} |
| **Technology** | {mtype} |
| **OEE Target** | {oee_tgt:.0%} |
| **Setup Target** | {stp_tgt} min |
| **Operator** | {row['OperatorID']} |
| **Part No.** | {row['ProductID']} |
| **Cycle Time** | {ct_min:.0f} min/part |
| **Target Speed** | {parts_hr} parts/hr |
""")
            st.divider()

            st.markdown("#### Recent Maintenance")
            recent_pm = (events[(events["MachineID"]==machine_id) & (events["IsPlanned"]==True)]
                         .sort_values("StartDateTime", ascending=False).head(3))
            if len(recent_pm) > 0:
                for _, pm in recent_pm.iterrows():
                    brd = PURPLE if "Setup" in str(pm.get("TypeName","")) else "#F39C12"
                    st.markdown(
                        f'<div style="background:{CARD};padding:8px 10px;border-radius:6px;'
                        f'margin-bottom:6px;border-left:3px solid {brd};">'
                        f'<span style="color:{brd};font-size:11px;">'
                        f'{pm["StartDateTime"].strftime("%Y-%m-%d %H:%M")}</span><br>'
                        f'<span style="font-size:12px;">{pm["TypeName"]}</span><br>'
                        f'<span style="opacity:0.65;font-size:11px;">{str(pm["Comments"])[:55]}</span>'
                        f'</div>', unsafe_allow_html=True,
                    )
            else:
                st.caption("No recent maintenance.")
            st.divider()

            st.markdown("#### Open Issues")
            open_wo = (worders[(worders["MachineID"]==machine_id) & (worders["Status"]=="Open")]
                       .sort_values("OpenDate", ascending=False).head(4))
            if len(open_wo) > 0:
                for _, wo in open_wo.iterrows():
                    tlbl   = wo.get("TypeName", wo["FailureModeID"])
                    odt    = pd.Timestamp(wo["OpenDate"]).strftime("%Y-%m-%d")
                    st.markdown(
                        f'<div style="background:{CARD};padding:8px 10px;border-radius:6px;'
                        f'margin-bottom:6px;border-left:3px solid {RED};">'
                        f'<span style="color:{RED};font-size:11px;">⚠ {wo["WOID"]}</span><br>'
                        f'<span style="font-size:12px;">{tlbl}</span><br>'
                        f'<span style="opacity:0.65;font-size:11px;">Opened: {odt}</span>'
                        f'</div>', unsafe_allow_html=True,
                    )
            else:
                st.success("No open work orders.")
            st.divider()

            st.markdown("#### Operator Notes")
            shift_notes = notes[notes["OrderID"] == order_id].sort_values("NoteTime")
            if len(shift_notes) > 0:
                for _, note in shift_notes.iterrows():
                    audio = (f'<span style="float:right;opacity:0.6;font-size:10px;">'
                             f'🎙 {note["AudioDuration_sec"]:.0f}s</span>'
                             if pd.notna(note.get("AudioDuration_sec")) else "")
                    st.markdown(
                        f'<div style="background:{CARD};padding:8px 10px;border-radius:6px;'
                        f'margin-bottom:6px;border-left:3px solid {ACCENT};">'
                        f'{audio}<span style="color:{ACCENT};font-size:11px;">'
                        f'● {note["NoteTime"].strftime("%H:%M")}</span><br>'
                        f'<span style="font-size:12px;">{note["NoteText"]}</span><br>'
                        f'<span style="opacity:0.6;font-size:11px;">{note["OperatorID"]}</span>'
                        f'</div>', unsafe_allow_html=True,
                    )
            else:
                st.caption("No operator notes this shift.")

    # ═══════════════════════════════════════════════════════════════════
    # DAY VIEW
    # ═══════════════════════════════════════════════════════════════════
    elif period_type == "Day":
        col_l, col_r = st.columns([2, 1], gap="medium")

        with col_l:
            # OEE by shift (3 bars)
            sh_agg = (cur.groupby("Shift")
                      .agg(OEE=("OEE","mean"), Avail=("Availability","mean"),
                           Perf=("Performance","mean"), Qual=("Quality","mean"))
                      .reindex(["Morning","Evening","Night"]).reset_index())
            fig_sh = go.Figure()
            for col_nm, color, lbl in [
                ("OEE",   ACCENT, "OEE"), ("Avail", BLUE, "Availability"),
                ("Perf",  GREEN,  "Performance"), ("Qual", PURPLE, "Quality"),
            ]:
                fig_sh.add_trace(go.Bar(x=sh_agg["Shift"], y=sh_agg[col_nm]*100,
                                       name=lbl, marker_color=color, opacity=0.85))
            fig_sh.add_hline(y=oee_tgt*100, line=dict(color=TEXT, dash="dash", width=1),
                             annotation_text=f"Target {oee_tgt:.0%}", annotation_font_color=TEXT)
            fig_sh.update_layout(
                title=f"OEE by Shift — {disp_name}  ·  {selected_date}",
                barmode="group", height=300,
                xaxis_title="Shift",
                yaxis=dict(title="Rate (%)", ticksuffix="%", range=[0,105]),
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                margin=dict(l=50, r=20, t=50, b=40),
                legend=dict(orientation="h", y=-0.25),
            )
            st.plotly_chart(fig_sh, use_container_width=True)
            info_box(
                "Grouped bars compare OEE and its three components across the three shifts of the day. "
                "A shift with low Availability and high Performance may indicate a slow start (warm-up issue). "
                "A shift with normal Availability but low Performance points to speed loss or micro-stops. "
                "The dashed line is the technology OEE target."
            )

            # Day downtime table
            st.markdown("**Downtime Events — Full Day**")
            day_evts = (events[(events["MachineID"]==machine_id) &
                               (events["StartDateTime"].dt.date == selected_date)]
                        .sort_values("StartDateTime"))
            if len(day_evts) > 0:
                disp_evts = day_evts[["StartDateTime","EndDateTime","TypeName","MinutesDown","IsPlanned"]].copy()
                disp_evts["Start"]    = disp_evts["StartDateTime"].dt.strftime("%H:%M")
                disp_evts["End"]      = disp_evts["EndDateTime"].dt.strftime("%H:%M")
                disp_evts["Type"]     = disp_evts["TypeName"]
                disp_evts["Min"]      = disp_evts["MinutesDown"].round(1)
                disp_evts["Planned"]  = disp_evts["IsPlanned"].map({True:"✓",False:"✗"})
                st.dataframe(disp_evts[["Start","End","Type","Min","Planned"]],
                             use_container_width=True, hide_index=True)
                info_box(
                    "All downtime events logged for this machine today, across all shifts. "
                    "✓ = planned stop (PM, setup, calibration). ✗ = unplanned failure. "
                    "Sort by Min (minutes) to identify the longest single event. "
                    "Multiple unplanned events in the same hour signal a recurring fault."
                )
            else:
                st.caption("No downtime events recorded today.")

        with col_r:
            st.markdown("#### Day Context")
            st.markdown(f"""
| | |
|---|---|
| **Date** | {selected_date} |
| **Machine** | {disp_name} |
| **Model** | {brand} |
| **VSM** | {vsm} |
| **Technology** | {mtype} |
| **OEE Target** | {oee_tgt:.0%} |
| **Shifts** | {len(cur)} |
| **Good Parts** | {good_v:,} |
| **Scrap Parts** | {scrap_v:,} |
| **Scrap Rate** | {scrap_r:.2%} |
""")
            st.divider()
            st.markdown("#### Open Issues")
            open_wo = (worders[(worders["MachineID"]==machine_id) & (worders["Status"]=="Open")]
                       .sort_values("OpenDate", ascending=False).head(5))
            if len(open_wo) > 0:
                for _, wo in open_wo.iterrows():
                    tlbl = wo.get("TypeName", wo["FailureModeID"])
                    odt  = pd.Timestamp(wo["OpenDate"]).strftime("%Y-%m-%d")
                    st.markdown(
                        f'<div style="background:{CARD};padding:8px 10px;border-radius:6px;'
                        f'margin-bottom:6px;border-left:3px solid {RED};">'
                        f'<span style="color:{RED};font-size:11px;">⚠ {wo["WOID"]}</span><br>'
                        f'<span style="font-size:12px;">{tlbl}</span><br>'
                        f'<span style="opacity:0.65;font-size:11px;">Opened: {odt}</span>'
                        f'</div>', unsafe_allow_html=True,
                    )
            else:
                st.success("No open work orders.")

    # ═══════════════════════════════════════════════════════════════════
    # MONTH VIEW
    # ═══════════════════════════════════════════════════════════════════
    elif period_type == "Month":
        col_l, col_r = st.columns([2, 1], gap="medium")

        with col_l:
            cur["Day"] = cur["Date"].dt.day
            daily = (cur.groupby("Day")[["OEE","Availability","Performance","Quality"]]
                     .mean().reset_index())
            fig_d = go.Figure()
            for col_nm, color, lbl in [
                ("OEE",ACCENT,"OEE"), ("Availability",BLUE,"Availability"),
                ("Performance",GREEN,"Performance"), ("Quality",PURPLE,"Quality"),
            ]:
                fig_d.add_trace(go.Scatter(
                    x=daily["Day"], y=daily[col_nm]*100, name=lbl,
                    line=dict(color=color, width=2.5 if col_nm=="OEE" else 1.5),
                    mode="lines+markers", marker=dict(size=4),
                    opacity=1.0 if col_nm=="OEE" else 0.75,
                ))
            fig_d.add_hline(y=oee_tgt*100, line=dict(color=TEXT, dash="dash", width=1),
                            annotation_text=f"Target {oee_tgt:.0%}", annotation_font_color=TEXT)
            fig_d.update_layout(
                title=f"Daily OEE — {disp_name}  ·  {MONTH_FULL[selected_month_op-1]} {selected_year_op}",
                xaxis=dict(title="Day of Month", tickmode="linear", dtick=5),
                yaxis=dict(title="Rate (%)", ticksuffix="%", range=[40,105]),
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                height=320, margin=dict(l=50, r=20, t=50, b=40),
                legend=dict(orientation="h", y=-0.25),
            )
            st.plotly_chart(fig_d, use_container_width=True)
            info_box(
                "Daily OEE trend for the selected month. Each point is the average across all shifts that day. "
                "Gaps in the line indicate non-production days (weekends, holidays). "
                "A consistent dip on specific days of the week may indicate a shift-specific issue. "
                "Availability dipping below Performance suggests unplanned stoppages dominate the loss."
            )

            # Month pareto
            m_evts = events[(events["MachineID"]==machine_id) &
                            (events["StartDateTime"].dt.year==selected_year_op) &
                            (events["StartDateTime"].dt.month==selected_month_op) &
                            (~events["IsPlanned"])]
            if len(m_evts) > 0:
                pareto = m_evts.groupby("TypeName")["MinutesDown"].sum().sort_values(ascending=False)
                cumpct = (pareto.cumsum()/pareto.sum()*100).round(1)
                fig_p  = go.Figure()
                fig_p.add_trace(go.Bar(x=pareto.index, y=(pareto/60).round(1),
                                       name="Hours", marker_color=RED, opacity=0.85))
                fig_p.add_trace(go.Scatter(x=pareto.index, y=cumpct.values,
                                           name="Cumulative %", yaxis="y2",
                                           line=dict(color=ACCENT, width=2),
                                           marker=dict(size=7), mode="lines+markers"))
                fig_p.update_layout(
                    title="Unplanned Downtime Pareto — Month",
                    xaxis=dict(tickangle=-30, tickfont=dict(size=9)),
                    yaxis=dict(title="Hours"), yaxis2=dict(title="Cumulative %", overlaying="y",
                               side="right", range=[0,110], ticksuffix="%"),
                    plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                    height=300, margin=dict(l=50, r=55, t=50, b=80),
                    legend=dict(orientation="h", y=-0.40),
                )
                st.plotly_chart(fig_p, use_container_width=True)
                info_box(
                    "Pareto of unplanned downtime for the month. The tallest bars represent the failure codes "
                    "that accumulated the most lost hours. Focus corrective action on codes to the LEFT of "
                    "where the cumulative % line crosses 80% — those few codes explain most of the downtime loss."
                )

        with col_r:
            st.markdown("#### Month Context")
            st.markdown(f"""
| | |
|---|---|
| **Period** | {MONTH_FULL[selected_month_op-1]} {selected_year_op} |
| **Machine** | {disp_name} |
| **Model** | {brand} |
| **VSM** | {vsm} / {mtype} |
| **OEE Target** | {oee_tgt:.0%} |
| **OEE Actual** | {oee_v:.1%} |
| **Gap** | {oee_gap:+.1f} pp |
| **Shifts** | {len(cur)} |
| **Good Parts** | {good_v:,} |
| **Scrap Rate** | {scrap_r:.2%} |
""")

    # ═══════════════════════════════════════════════════════════════════
    # YEAR VIEW
    # ═══════════════════════════════════════════════════════════════════
    else:
        col_l, col_r = st.columns([2, 1], gap="medium")

        with col_l:
            cur["YM"] = cur["Date"].dt.to_period("M").dt.to_timestamp()
            monthly   = (cur.groupby("YM")[["OEE","Availability","Performance","Quality"]]
                         .mean().reset_index().sort_values("YM"))
            fig_y = go.Figure()
            for col_nm, color, lbl in [
                ("OEE",ACCENT,"OEE"), ("Availability",BLUE,"Availability"),
                ("Performance",GREEN,"Performance"), ("Quality",PURPLE,"Quality"),
            ]:
                fig_y.add_trace(go.Scatter(
                    x=monthly["YM"], y=monthly[col_nm]*100, name=lbl,
                    line=dict(color=color, width=2.5 if col_nm=="OEE" else 1.5),
                    mode="lines", opacity=1.0 if col_nm=="OEE" else 0.75,
                ))
            fig_y.add_hline(y=oee_tgt*100, line=dict(color=TEXT, dash="dash", width=1),
                            annotation_text=f"Target {oee_tgt:.0%}", annotation_font_color=TEXT)
            fig_y.update_layout(
                title=f"Monthly OEE — {disp_name}  ·  {selected_year_op}  — A · P · Q",
                xaxis_title="Month",
                yaxis=dict(title="Rate (%)", ticksuffix="%", range=[40,105]),
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                height=320, margin=dict(l=50, r=20, t=50, b=40),
                legend=dict(orientation="h", y=-0.25),
            )
            st.plotly_chart(fig_y, use_container_width=True)
            info_box(
                "Monthly OEE trend for the selected year decomposed into Availability (A), "
                "Performance (P), and Quality (Q). A × P × Q = OEE. "
                "If OEE is below target but Quality is near 99%, the loss is in A or P. "
                "Identify which component drags OEE, then use the Historical tab for "
                "deeper multi-year comparison and downtime Pareto."
            )

            # Quarter comparison
            cur["Quarter"] = "Q" + cur["Date"].dt.quarter.astype(str)
            q_agg = (cur.groupby("Quarter")["OEE"].mean().reset_index()
                     .sort_values("Quarter"))
            fig_q = px.bar(q_agg, x="Quarter", y="OEE",
                           color="Quarter",
                           color_discrete_sequence=[BLUE, GREEN, ACCENT, PURPLE],
                           title=f"OEE by Quarter — {selected_year_op}",
                           height=260)
            fig_q.add_hline(y=oee_tgt, line=dict(color=TEXT, dash="dash", width=1))
            fig_q.update_layout(
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                yaxis=dict(tickformat=".0%", title="OEE", range=[0,1]),
                margin=dict(l=50, r=20, t=50, b=40), showlegend=False,
            )
            st.plotly_chart(fig_q, use_container_width=True)

        with col_r:
            st.markdown("#### Year Context")
            st.markdown(f"""
| | |
|---|---|
| **Year** | {selected_year_op} |
| **Machine** | {disp_name} |
| **Model** | {brand} |
| **VSM** | {vsm} / {mtype} |
| **OEE Target** | {oee_tgt:.0%} |
| **OEE Actual** | {oee_v:.1%} |
| **Gap** | {oee_gap:+.1f} pp |
| **Shifts** | {len(cur)} |
| **Good Parts** | {good_v:,} |
| **Scrap Rate** | {scrap_r:.2%} |
""")
            st.divider()
            st.markdown("**Quarter Summary**")
            cur2 = cur.copy()
            cur2["Quarter"] = "Q" + cur2["Date"].dt.quarter.astype(str)
            q_tbl = cur2.groupby("Quarter").agg(
                OEE=("OEE","mean"), Avail=("Availability","mean"),
                Perf=("Performance","mean"), Qual=("Quality","mean"),
            )
            for c in q_tbl.columns:
                q_tbl[c] = q_tbl[c].apply(lambda v: f"{v:.1%}")
            st.dataframe(q_tbl, use_container_width=True)


# ═════════════════════════════════════════════════════════════════════════════
# TAB 2 — HISTORICAL (3 YEARS)
# ═════════════════════════════════════════════════════════════════════════════
with tab_hist:

    if not hist_years:
        st.warning("Select at least one year in the sidebar.")
        st.stop()

    hist = orders[(orders["MachineID"]==machine_id) &
                  (orders["Year"].isin(hist_years))].copy()

    if len(hist) == 0:
        st.warning("No historical data for selected filters.")
        st.stop()

    st.subheader(
        f"Historical OEE — {disp_name}  ({brand})  |  VSM: {vsm}  ·  {mtype}  ·  Target ({area}): {oee_tgt:.0%}"
    )

    h1, h2, h3, h4, h5 = st.columns(5)
    h1.metric("OEE Mean",     f"{hist['OEE'].mean():.1%}",
              f"{(hist['OEE'].mean()-oee_tgt)*100:+.1f} pp vs {oee_tgt:.0%} ({area})")
    h2.metric("Availability", f"{hist['Availability'].mean():.1%}")
    h3.metric("Performance",  f"{hist['Performance'].mean():.1%}")
    h4.metric("Quality",      f"{hist['Quality'].mean():.1%}")
    h5.metric("Shifts",       f"{len(hist):,}")

    st.divider()
    row1a, row1b = st.columns(2)

    with row1a:
        hist["YM"] = hist["Date"].dt.to_period("M").dt.to_timestamp()
        monthly = (hist.groupby("YM")[["OEE","Availability","Performance","Quality"]]
                   .mean().reset_index().sort_values("YM"))
        fig_m = go.Figure()
        for col_nm, color, lbl in [
            ("OEE",ACCENT,"OEE"), ("Availability",BLUE,"Availability"),
            ("Performance",GREEN,"Performance"), ("Quality",PURPLE,"Quality"),
        ]:
            fig_m.add_trace(go.Scatter(
                x=monthly["YM"], y=monthly[col_nm]*100, name=lbl,
                line=dict(color=color, width=2.5 if col_nm=="OEE" else 1.5),
                mode="lines", opacity=1.0 if col_nm=="OEE" else 0.70,
            ))
        fig_m.add_hline(y=oee_tgt*100, line=dict(color=TEXT, dash="dash", width=1),
                        annotation_text=f"Target {oee_tgt:.0%} ({area})",
                        annotation_font_color=TEXT)
        fig_m.update_layout(
            title="Monthly OEE Trend — A · P · Q",
            xaxis_title="Month",
            yaxis=dict(title="Rate (%)", ticksuffix="%", range=[40,105]),
            plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
            height=320, margin=dict(l=50, r=20, t=50, b=40),
            legend=dict(orientation="h", y=-0.25),
        )
        st.plotly_chart(fig_m, use_container_width=True)
        info_box(
            "Multi-year monthly OEE trend. The gold line (OEE) is the product of the three component lines. "
            "Use this chart to identify seasonality (summer dips, year-end spikes) and confirm whether "
            "year-over-year improvement is real and sustained, or just driven by one strong quarter. "
            "A widening gap between Availability and OEE means Performance or Quality is deteriorating."
        )

    with row1b:
        mach_ev = events[(events["MachineID"]==machine_id) & (~events["IsPlanned"])]
        if len(mach_ev) > 0:
            pareto = mach_ev.groupby("TypeName")["MinutesDown"].sum().sort_values(ascending=False)
            cumpct = (pareto.cumsum()/pareto.sum()*100).round(1)
            fig_p  = go.Figure()
            fig_p.add_trace(go.Bar(x=pareto.index, y=(pareto/60).round(1),
                                   name="Hours", marker_color=RED, opacity=0.85))
            fig_p.add_trace(go.Scatter(x=pareto.index, y=cumpct.values,
                                       name="Cumulative %", yaxis="y2",
                                       line=dict(color=ACCENT, width=2),
                                       marker=dict(size=7), mode="lines+markers"))
            fig_p.update_layout(
                title="Unplanned Downtime — Pareto (3-Year)",
                xaxis=dict(tickangle=-30, tickfont=dict(size=9)),
                yaxis=dict(title="Hours"),
                yaxis2=dict(title="Cumulative %", overlaying="y", side="right",
                            range=[0,110], ticksuffix="%"),
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                height=320, margin=dict(l=50, r=55, t=50, b=80),
                legend=dict(orientation="h", y=-0.38),
            )
            st.plotly_chart(fig_p, use_container_width=True)
            info_box(
                "3-year accumulated unplanned downtime ranked by total lost hours. "
                "The Pareto principle states that ~80% of downtime comes from ~20% of failure types. "
                "Find where the orange cumulative line crosses 80% — every bar to the LEFT of that "
                "point is a priority for engineering corrective action or spare parts investment. "
                "Bars to the right are noise in the 3-year view."
            )

    row2a, row2b = st.columns(2)

    with row2a:
        shift_yr = hist.groupby(["Year","Shift"])["OEE"].mean().reset_index()
        fig_sy = px.bar(
            shift_yr, x="Shift", y="OEE", color="Year",
            barmode="group",
            color_discrete_sequence=[BLUE, GREEN, ACCENT],
            title=f"OEE by Shift and Year — VSM {vsm} · {mtype}",
            height=300,
            category_orders={"Shift":["Morning","Evening","Night"]},
        )
        fig_sy.add_hline(y=oee_tgt, line=dict(color=TEXT, dash="dash", width=1),
                         annotation_text=f"{oee_tgt:.0%} ({area})",
                         annotation_font_color=TEXT)
        fig_sy.update_layout(
            plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
            yaxis=dict(tickformat=".0%", title="OEE", range=[0,1]),
            margin=dict(l=50, r=20, t=50, b=40),
        )
        st.plotly_chart(fig_sy, use_container_width=True)
        info_box(
            "Grouped bars compare average OEE per shift across years. "
            "If one shift (e.g. Night) is consistently below others, the root cause is likely "
            "operator-related (supervision, training, fatigue) or maintenance coverage gaps. "
            "Improvement is genuine when ALL shifts move closer to target simultaneously. "
            "A single shift improving while others stay flat may indicate selective reporting."
        )

    with row2b:
        yr_agg = hist.groupby("Year").agg(
            OEE=("OEE","mean"), Avail=("Availability","mean"),
            Perf=("Performance","mean"), Qual=("Quality","mean"),
            GoodQty=("GoodQty","sum"), ScrapQty=("ScrapQty","sum"),
            Shifts=("OrderID","count"),
        )
        yr_agg["Scrap_%"] = (yr_agg["ScrapQty"]/(yr_agg["GoodQty"]+yr_agg["ScrapQty"])*100).round(2)
        disp_yr = yr_agg[["OEE","Avail","Perf","Qual","Scrap_%","Shifts"]].copy()
        for c in ["OEE","Avail","Perf","Qual"]:
            disp_yr[c] = disp_yr[c].apply(lambda v: f"{v:.1%}")
        disp_yr["Scrap_%"] = disp_yr["Scrap_%"].apply(lambda v: f"{v:.2f}%")
        disp_yr.columns = ["OEE","Availability","Performance","Quality","Scrap Rate","Shifts"]
        st.markdown("**Annual Summary**")
        st.dataframe(disp_yr, use_container_width=True)
        info_box(
            "Annual aggregates across all shifts and all orders for the selected years. "
            "OEE = Availability × Performance × Quality. Scrap Rate = Scrap / (Good + Scrap). "
            "Year-over-year OEE growth of 2–3 pp is considered solid continuous improvement. "
            "A rising Scrap Rate alongside improving Availability suggests the machine is running more "
            "but producing lower quality — a sign that Performance targets are being met by sacrificing Quality."
        )

        st.markdown(f"**Gap to Target ({oee_tgt:.0%} — {area})**")
        gap_data = yr_agg["OEE"].apply(lambda v: f"{(v-oee_tgt)*100:+.1f} pp")
        st.dataframe(gap_data.rename(f"Gap vs {oee_tgt:.0%}"), use_container_width=True)


# ═════════════════════════════════════════════════════════════════════════════
# TAB 3 — PREDICTIVE — AVAILABILITY
# ═════════════════════════════════════════════════════════════════════════════
with tab_pred:

    # ── load model (cached) ───────────────────────────────────────────────────
    catalog_merged = catalog.copy()
    clf, FEAT_COLS, le, cv_acc, mtbf_df, unpl_tr, mach_enc, mach_feat_cols = (
        train_avail_models(_orders=orders, _events=events, _machines=machines)
    )

    # ── add friendly names to MTBF table ─────────────────────────────────────
    mtbf_df = mtbf_df.merge(
        machines[["MachineID","VSM","Area","MachineType"]], on="MachineID", how="left"
    )
    mtbf_df["Name"] = mtbf_df["MachineID"].map(DISPLAY_NAME)
    mtbf_df["risk_color"] = mtbf_df["risk_ratio"].apply(
        lambda r: RED if r >= 1.5 else ("#F39C12" if r >= 0.8 else GREEN)
    )

    # ── Section header ────────────────────────────────────────────────────────
    st.markdown(
        f'<div style="padding:4px 0 14px;">'
        f'<span style="font-size:16px;font-weight:700;color:{ACCENT};">🤖 Predictive Availability</span>'
        f'&nbsp;&nbsp;<span style="font-size:12px;color:{TEXT};opacity:0.55;">'
        f'Machine: <b style="color:white;">{disp_name}</b>'
        f'&nbsp;·&nbsp;CV Accuracy: <b style="color:{GREEN};">{cv_acc:.1%}</b>'
        f'&nbsp;·&nbsp;{len(unpl_tr):,} unplanned events used for training'
        f'</span></div>',
        unsafe_allow_html=True,
    )

    # ══════════════════════════════════════════════════════════════════════════
    # MODEL A — FAILURE TYPE CLASSIFIER
    # ══════════════════════════════════════════════════════════════════════════
    st.markdown(
        f'<div style="font-size:13px;font-weight:600;color:{BLUE};margin-bottom:6px;">'
        f'Model A — Failure Type Probability</div>',
        unsafe_allow_html=True,
    )

    # ── Build feature vector for selected machine ─────────────────────────────
    mach_row = mach_enc[mach_enc["MachineID"] == machine_id]

    if len(mach_row) > 0 and len(unpl_tr[unpl_tr["MachineID"] == machine_id]) >= 3:
        m_unpl = unpl_tr[unpl_tr["MachineID"] == machine_id].sort_values("StartDateTime")

        # Recent history stats
        rec_failures_30 = int(
            m_unpl[m_unpl["StartDateTime"] >= m_unpl["StartDateTime"].max() - pd.Timedelta(days=30)]
            .shape[0]
        )
        avg_oee_7   = float(
            orders[(orders["MachineID"] == machine_id) &
                   (orders["Date"] >= orders["Date"].max() - pd.Timedelta(days=7))]["OEE"].mean()
            if len(orders[(orders["MachineID"] == machine_id) &
                           (orders["Date"] >= orders["Date"].max() - pd.Timedelta(days=7))]) > 0
            else 0.70
        )
        avg_avail_7 = float(
            orders[(orders["MachineID"] == machine_id) &
                   (orders["Date"] >= orders["Date"].max() - pd.Timedelta(days=7))]["Availability"].mean()
            if len(orders[(orders["MachineID"] == machine_id) &
                           (orders["Date"] >= orders["Date"].max() - pd.Timedelta(days=7))]) > 0
            else 0.80
        )
        last_failure_dt = m_unpl["StartDateTime"].max()
        gap_days_now    = float((pd.Timestamp("2024-12-31") - last_failure_dt).total_seconds() / 86400)
        gap_days_now    = float(np.clip(gap_days_now, 0, 120))

        # days_since_pm
        plan_m = events[(events["MachineID"] == machine_id) & events["IsPlanned"]]
        if len(plan_m) > 0:
            last_pm = pd.to_datetime(plan_m["StartDateTime"]).max()
            dspm    = float((pd.Timestamp("2024-12-31") - last_pm).total_seconds() / 86400)
            dspm    = float(np.clip(dspm, 0, 120))
        else:
            dspm = 90.0

        # Scalar features
        feat_scalar = {
            "month": 12, "q3": 0, "dow": 0,
            "gap_days": gap_days_now,
            "days_since_pm": dspm,
            "failures_30d": rec_failures_30,
            "avg_oee_7d": avg_oee_7,
            "avg_avail_7d": avg_avail_7,
            "MinutesDown": float(m_unpl["MinutesDown"].median()),
        }
        feat_vec = pd.DataFrame([feat_scalar])
        for c in mach_feat_cols:
            feat_vec[c] = float(mach_row[c].values[0]) if c in mach_row.columns else 0.0
        feat_vec = feat_vec[FEAT_COLS].fillna(0)

        proba = clf.predict_proba(feat_vec)[0]
        proba_df = pd.DataFrame({
            "Failure Type": le.classes_,
            "Probability": proba,
        }).sort_values("Probability", ascending=True).tail(12)

        # ── Historical context per failure type (for the recommendation panel) ─
        hist_by_type = (
            unpl_tr[unpl_tr["MachineID"] == machine_id]
            .groupby("TypeName")
            .agg(
                occurrences=("DowntimeEventID", "count"),
                avg_min=("MinutesDown", "mean"),
                last_date=("StartDateTime", "max"),
            )
            .reset_index()
        )

        # dept → (label, color)
        DEPT_STYLE = {
            "Maintenance":  ("🔧 Maintenance",  TEAL),
            "Quality":      ("🎯 Quality",       PURPLE),
            "Logistics":    ("📦 Logistics",     ACCENT),
            "Manufacturing":("⚙️ Manufacturing", BLUE),
            "HSE":          ("🦺 HSE / Safety",  GREEN),
        }

        # TypeName (exact from catalog) → (icon, dept, action)
        ACTION_MAP = {
            "Spindle Fault":               ("⚙️",  "Maintenance",   "Inspect spindle bearings and lubrication. Check runout with dial indicator. Open corrective WO."),
            "Drive / Electrical Fault":    ("⚡",  "Maintenance",   "Check VFD alarms and motor insulation. Inspect control cabinet wiring and fuses."),
            "Tool Breakage":               ("🔩",  "Maintenance",   "Replace broken tooling immediately. Review tool-life limits in MES — reduce if recurring."),
            "Coolant System Fault":        ("🌡",  "Maintenance",   "Check coolant pump, filter condition and concentration. Flush circuit if contaminated."),
            "Axis Calibration Error":      ("📐",  "Maintenance",   "Run axis calibration routine. Verify encoder feedback and servo drive parameters."),
            "Material Shortage":           ("📦",  "Logistics",     "Raise urgent material request to Logistics / Purchasing. Check safety stock levels and reorder point."),
            "Quality Hold — Dimension OOT":("🎯",  "Quality",       "Stop production. Quarantine last batch. Quality Engineer to perform MSA and root-cause on tooling / fixture."),
            "Minor Stop / Microjam":       ("⚙️",  "Manufacturing", "Clear obstruction and log in OEE system. If recurring >3× per shift, escalate to process engineering."),
            "Nozzle Clog":                 ("💧",  "Maintenance",   "Purge and clean spray nozzles. Check paint viscosity and filter upstream."),
            "Paint Pressure Loss":         ("🔧",  "Maintenance",   "Inspect pressure regulator, pump seals and supply hoses. Check compressor output."),
            "Filter Saturation":           ("🌬",  "Maintenance",   "Replace saturated filter elements. Update PM frequency if interval is too long."),
            "Booth Temperature Alarm":     ("🌡",  "Maintenance",   "Check HVAC dampers and thermostat. Verify booth exhaust fan is running at correct speed."),
            "Conveyor Chain Jam":          ("⛓",  "Maintenance",   "Clear jam, inspect chain tension and lubrication. Check drive sprocket for wear."),
            "Paint Pump Failure":          ("💧",  "Maintenance",   "Replace pump or repair seals. Flush lines before restart. Log pump hours in CMMS."),
            "Fixture / Jig Fault":         ("🔩",  "Manufacturing", "Inspect fixture for wear or misalignment. Quality to verify part datum before resuming production."),
            "Torque Fault — Out of Spec":  ("🎯",  "Quality",       "Stop assembly station. Verify torque wrench calibration. Quality to re-inspect last X assemblies per control plan."),
            "Part Misalignment / Jam":     ("⚙️",  "Manufacturing", "Clear jam and check feeder / infeed guide alignment. Review operator loading procedure."),
            "Pneumatic System Failure":    ("🌬",  "Maintenance",   "Check air supply pressure, solenoid valves and pneumatic cylinders. Inspect for leaks."),
            "Vision / Sensor Error":       ("👁",  "Quality",       "Clean camera lens and check lighting. Re-teach vision program if part presentation changed."),
            "Quality Hold — Assembly Defect":("🎯","Quality",       "Quarantine suspect assemblies. Quality to perform 100% inspection. Root-cause: fixture, torque or operator method."),
            "Scheduled Maintenance":       ("📋",  "Maintenance",   "Confirm PM checklist is complete and all items signed off. Update CMMS with actual labor and parts used."),
            "Product Changeover":          ("🔄",  "Manufacturing", "Verify new product setup against change-over standard. Run first-article before releasing to production."),
            "Safety / 5S Meeting":         ("🦺",  "HSE",           "Ensure attendance is logged. Update safety board. Action items from meeting to be assigned and dated."),
            "Tooling Change (PM)":         ("🔩",  "Maintenance",   "Replace tooling per PM schedule. Record actual tool life in CMMS. Adjust PM interval if needed."),
        }
        DEFAULT_ACTION = ("🔧", "Maintenance", "Notify maintenance team and open a corrective work order in CMMS.")

        col_a1, col_a2 = st.columns([3, 2])

        with col_a1:
            # Sort descending for the chart (highest probability at top)
            proba_chart = proba_df.sort_values("Probability", ascending=True)
            bar_colors = [
                RED if p >= 0.20 else ("#F39C12" if p >= 0.10 else BLUE)
                for p in proba_chart["Probability"]
            ]
            fig_proba = go.Figure(go.Bar(
                x=proba_chart["Probability"],
                y=proba_chart["Failure Type"],
                orientation="h",
                marker_color=bar_colors,
                text=[f"{p:.1%}" for p in proba_chart["Probability"]],
                textposition="outside",
                cliponaxis=False,
            ))
            fig_proba.update_layout(
                title=f"Next Failure Probability — {disp_name}",
                xaxis=dict(tickformat=".0%", title="Probability",
                           range=[0, min(1.0, proba_chart["Probability"].max() * 1.45 + 0.04)]),
                yaxis=dict(title=""),
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                height=400, margin=dict(l=20, r=70, t=50, b=30),
            )
            st.plotly_chart(fig_proba, use_container_width=True)

        with col_a2:
            # ── Top 3 failure types as actionable recommendation cards ────────
            top3 = (proba_df.sort_values("Probability", ascending=False)
                            .head(3)
                            .reset_index(drop=True))

            st.markdown(
                f'<div style="font-size:12px;font-weight:600;color:{TEXT};'
                f'opacity:0.7;margin-bottom:8px;text-transform:uppercase;'
                f'letter-spacing:0.6px;">Maintenance Recommendations</div>',
                unsafe_allow_html=True,
            )

            for rank, r_row in top3.iterrows():
                ftype = r_row["Failure Type"]
                prob  = r_row["Probability"]
                icon, dept, action = ACTION_MAP.get(ftype, DEFAULT_ACTION)
                dept_label, dept_color = DEPT_STYLE.get(dept, ("🔧 Maintenance", TEAL))

                # Historical stats for this failure type on this machine
                h = hist_by_type[hist_by_type["TypeName"] == ftype]
                if len(h) > 0:
                    occ      = int(h.iloc[0]["occurrences"])
                    avg_min  = float(h.iloc[0]["avg_min"])
                    last_dt  = pd.to_datetime(h.iloc[0]["last_date"])
                    last_str = last_dt.strftime("%b %d, %Y")
                    hist_txt = (f"{occ} occurrences · avg {avg_min:.0f} min lost · "
                                f"last: {last_str}")
                else:
                    hist_txt = "No prior history on this machine"

                if prob >= 0.20:
                    bdr, bg_op = RED, "rgba(231,76,60,0.08)"
                    badge_col, badge_txt = RED, "HIGH"
                elif prob >= 0.10:
                    bdr, bg_op = "#F39C12", "rgba(243,156,18,0.08)"
                    badge_col, badge_txt = "#F39C12", "WATCH"
                else:
                    bdr, bg_op = BLUE, "rgba(76,155,232,0.06)"
                    badge_col, badge_txt = BLUE, "LOW"

                st.markdown(
                    f'<div style="background:{bg_op};border:1px solid {bdr};'
                    f'border-radius:8px;padding:10px 12px;margin-bottom:8px;">'
                    # row 1: failure type + risk badge
                    f'<div style="display:flex;justify-content:space-between;'
                    f'align-items:center;margin-bottom:3px;">'
                    f'<span style="font-size:12px;font-weight:600;color:white;">'
                    f'{icon}&nbsp;{ftype}</span>'
                    f'<span style="font-size:10px;font-weight:700;color:{badge_col};'
                    f'background:rgba(0,0,0,0.25);border-radius:3px;'
                    f'padding:1px 6px;">{badge_txt}&nbsp;{prob:.0%}</span>'
                    f'</div>'
                    # row 2: department responsible
                    f'<div style="margin-bottom:5px;">'
                    f'<span style="font-size:10px;font-weight:600;color:{dept_color};'
                    f'background:rgba(0,0,0,0.20);border-radius:3px;'
                    f'padding:1px 7px;">→ {dept_label}</span>'
                    f'</div>'
                    # row 3: action text
                    f'<div style="font-size:11px;color:{TEXT};margin-bottom:5px;'
                    f'line-height:1.4;">{action}</div>'
                    # row 4: historical footnote
                    f'<div style="font-size:10px;color:{TEXT};opacity:0.40;">'
                    f'📊 {hist_txt}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

        info_box(
            "The probability bar shows how likely each failure type is to occur next on this machine, "
            "based on a Random Forest model trained on 3 years of unplanned downtime events. "
            "The recommendation cards translate model output into plain-language actions for maintenance teams. "
            "Red = schedule intervention now. Yellow = monitor closely. Blue = low immediate risk. "
            "Historical stats (occurrences, avg downtime, last event) come directly from plant records."
        )

    else:
        st.info(f"Not enough unplanned downtime history for {disp_name} to run the classifier. "
                "Select a machine with more recorded failures.")

    st.markdown("<hr style='border-color:rgba(255,255,255,0.08);margin:18px 0;'>",
                unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════════════════
    # MODEL B — MTBF & RISK
    # ══════════════════════════════════════════════════════════════════════════
    st.markdown(
        f'<div style="font-size:13px;font-weight:600;color:{TEAL};margin-bottom:2px;">'
        f'Model B — Mean Time Between Failures (MTBF) & Risk Index</div>'
        f'<div style="font-size:10px;color:{TEXT};opacity:0.45;margin-bottom:8px;">'
        f'MTBF ponderado por recencia (vida media = 6 meses) · '
        f'solo fallas significativas ≥ 60 min · '
        f'micro-paros (&lt;60 min) pertenecen a Performance, no a Availability</div>',
        unsafe_allow_html=True,
    )

    # ── ROW 1: gauge (left) + scatter (right) ────────────────────────────────
    col_b1, col_b2 = st.columns([1, 2.8])

    # ── MTBF gauge for selected machine ──────────────────────────────────────
    with col_b1:
        mrow = mtbf_df[mtbf_df["MachineID"] == machine_id]
        if len(mrow) > 0:
            m = mrow.iloc[0]
            mtbf_val   = float(m["MTBF_shifts"])
            mttr_val   = float(m["MTTR_min"])
            avail_th   = float(m["Avail_theoretical"])
            risk_val   = float(m["risk_ratio"])
            since_val  = float(m["shifts_since_last"])
            n_fail     = int(m["n_failures"])
            ess_val    = int(m["eff_sample"])

            gauge_color = RED if risk_val >= 1.5 else ("#F39C12" if risk_val >= 0.8 else GREEN)

            fig_gauge = go.Figure(go.Indicator(
                mode="gauge+number+delta",
                value=risk_val,
                number=dict(suffix="×", font=dict(size=28, color=gauge_color)),
                delta=dict(reference=1.0, increasing=dict(color=RED), decreasing=dict(color=GREEN)),
                gauge=dict(
                    axis=dict(range=[0, 3], tickvals=[0, 0.8, 1.5, 3],
                              ticktext=["0", "0.8", "1.5", "3"],
                              tickfont=dict(size=9), tickcolor=TEXT),
                    bar=dict(color=gauge_color, thickness=0.25),
                    bgcolor=CARD,
                    bordercolor=CARD,
                    steps=[
                        dict(range=[0,    0.8], color="rgba(46,204,113,0.12)"),
                        dict(range=[0.8,  1.5], color="rgba(243,156,18,0.14)"),
                        dict(range=[1.5,  3.0], color="rgba(231,76,60,0.16)"),
                    ],
                    threshold=dict(
                        line=dict(color=TEXT, width=2), thickness=0.75, value=1.0
                    ),
                ),
                title=dict(text=f"<b>{disp_name}</b><br><span style='font-size:11px'>Risk Index</span>",
                           font=dict(size=13, color=TEXT)),
            ))
            fig_gauge.update_layout(
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                height=260, margin=dict(l=10, r=10, t=10, b=5),
            )
            st.plotly_chart(fig_gauge, use_container_width=True)

            # KPIs below gauge
            avail_real = float(
                orders[orders["MachineID"] == machine_id]["Availability"].mean()
            )
            # gap = real - theoretical:
            #   negative → real is WORSE than theory → hidden losses (RED)
            #   positive → real is BETTER than theory → team is overperforming (GREEN)
            avail_gap = avail_real - avail_th
            if avail_gap >= 0:
                avail_gap_col  = GREEN
                avail_gap_note = "real supera lo teórico"
            elif avail_gap >= -0.03:
                avail_gap_col  = "#F39C12"
                avail_gap_note = "pérdidas ocultas menores"
            else:
                avail_gap_col  = RED
                avail_gap_note = "pérdidas ocultas — revisar"

            st.markdown(
                f'<div style="background:{CARD};border-radius:6px;padding:10px 13px;'
                f'border-left:3px solid {gauge_color};font-size:11px;color:{TEXT};'
                f'line-height:1.8;">'
                f'<div style="display:grid;grid-template-columns:auto 1fr;gap:3px 12px;">'
                # MTBF
                f'<span style="opacity:0.50;">MTBF</span>'
                f'<span><b>{mtbf_val:.1f} sh</b> · {mtbf_val*8:.0f} h</span>'
                # MTTR
                f'<span style="opacity:0.50;">MTTR</span>'
                f'<span><b>{mttr_val:.0f} min</b> · {mttr_val/60:.1f} h</span>'
                # divider-like spacing
                f'<span style="opacity:0.20;font-size:8px;">──</span>'
                f'<span style="opacity:0.20;font-size:8px;">──────────</span>'
                # Avail. teórica
                f'<span style="opacity:0.50;">Avail. teórica</span>'
                f'<span><b>{avail_th:.1%}</b>'
                f'<span style="opacity:0.40;font-size:10px;"> MTBF/(MTBF+MTTR)</span></span>'
                # Avail. real
                f'<span style="opacity:0.50;">Avail. real</span>'
                f'<span><b>{avail_real:.1%}</b> '
                f'<span style="color:{avail_gap_col};">({avail_gap:+.1%})</span></span>'
                # gap note
                f'<span></span>'
                f'<span style="font-size:9px;color:{avail_gap_col};opacity:0.8;">'
                f'↳ {avail_gap_note}</span>'
                # divider
                f'<span style="opacity:0.20;font-size:8px;">──</span>'
                f'<span style="opacity:0.20;font-size:8px;">──────────</span>'
                # Sin falla
                f'<span style="opacity:0.50;">Sin falla</span>'
                f'<span><b>{since_val:.1f} sh</b></span>'
                # Fallas
                f'<span style="opacity:0.50;">Fallas ≥60min</span>'
                f'<span><b>{n_fail:,}</b> en 3 años</span>'
                # ESS — confidence indicator
                f'<span style="opacity:0.20;font-size:8px;">──</span>'
                f'<span style="opacity:0.20;font-size:8px;">──────────</span>'
                f'<span style="opacity:0.50;">Confianza</span>'
                f'<span>'
                + (
                    f'<b style="color:{GREEN};">Alta</b>'
                    f'<span style="opacity:0.45;font-size:9px;"> (ESS={ess_val})</span>'
                    if ess_val >= 30 else (
                    f'<b style="color:#F39C12;">Media</b>'
                    f'<span style="opacity:0.45;font-size:9px;"> (ESS={ess_val})</span>'
                    if ess_val >= 10 else
                    f'<b style="color:{RED};">Baja</b>'
                    f'<span style="opacity:0.45;font-size:9px;"> (ESS={ess_val}, pocos datos recientes)</span>'
                    )
                ) +
                f'</span>'
                f'</div>'
                f'</div>',
                unsafe_allow_html=True,
            )
        else:
            st.info(f"Insufficient failure history for {disp_name}.")

    # ── Fleet scatter: MTBF vs shifts_since_last ─────────────────────────────
    with col_b2:
        if len(mtbf_df) > 0:
            # diagonal risk line (y = x means exactly 1 MTBF elapsed)
            max_axis = float(mtbf_df["MTBF_shifts"].max()) * 1.15
            diag_x   = [0, max_axis]
            diag_y   = [0, max_axis]

            fig_scatter = go.Figure()
            # danger zone shading above diagonal
            fig_scatter.add_trace(go.Scatter(
                x=[0, max_axis, max_axis, 0],
                y=[0, max_axis, max_axis * 2, 0],
                fill="toself",
                fillcolor="rgba(231,76,60,0.06)",
                line=dict(width=0),
                showlegend=False,
                hoverinfo="skip",
            ))
            # diagonal
            fig_scatter.add_trace(go.Scatter(
                x=diag_x, y=diag_y,
                mode="lines",
                line=dict(color=TEXT, dash="dot", width=1),
                name="MTBF boundary",
                hoverinfo="skip",
            ))

            # Always label: selected machine + worst MTBF + best MTBF + highest risk
            always_label = set([
                machine_id,
                mtbf_df.loc[mtbf_df["MTBF_shifts"].idxmin(), "MachineID"],
                mtbf_df.loc[mtbf_df["MTBF_shifts"].idxmax(), "MachineID"],
                mtbf_df.loc[mtbf_df["risk_ratio"].idxmax(), "MachineID"],
            ])

            for _, r in mtbf_df.iterrows():
                is_sel   = (r["MachineID"] == machine_id)
                show_lbl = (r["MachineID"] in always_label)
                fig_scatter.add_trace(go.Scatter(
                    x=[r["MTBF_shifts"]],
                    y=[r["shifts_since_last"]],
                    mode="markers+text" if show_lbl else "markers",
                    marker=dict(
                        size=14 if is_sel else 9,
                        color=r["risk_color"],
                        symbol="star" if is_sel else "circle",
                        line=dict(width=2 if is_sel else 0.5, color="white"),
                    ),
                    text=[r["Name"]] if show_lbl else None,
                    textposition="top center",
                    textfont=dict(size=9, color="white"),
                    name=str(r["Name"]),
                    customdata=[[
                        r["Name"], r["VSM"], r["MTBF_shifts"],
                        r["shifts_since_last"], r["risk_ratio"], r["n_failures"],
                        r.get("MTTR_min", 0),
                    ]],
                    hovertemplate=(
                        "<b>%{customdata[0]}</b>  (VSM %{customdata[1]})<br>"
                        "MTBF: %{customdata[2]:.1f} shifts · "
                        "MTTR: %{customdata[6]:.0f} min<br>"
                        "Sin falla: %{customdata[3]:.1f} shifts<br>"
                        "Risk Index: <b>%{customdata[4]:.2f}×</b><br>"
                        "Fallas ≥60 min (3yr): %{customdata[5]}"
                        "<extra></extra>"
                    ),
                    showlegend=False,
                ))

            fig_scatter.update_layout(
                title="Fleet MTBF vs Shifts Since Last Failure  (fallas ≥ 60 min)",
                xaxis=dict(title="MTBF (turnos)", range=[0, max_axis]),
                yaxis=dict(title="Turnos sin falla", range=[0, max_axis * 1.25]),
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                height=460, margin=dict(l=55, r=30, t=50, b=45),
            )
            st.plotly_chart(fig_scatter, use_container_width=True)

    # ── ROW 2: full-width risk table ──────────────────────────────────────────
    st.markdown("<div style='margin-top:4px;'>", unsafe_allow_html=True)
    if len(mtbf_df) > 0:
        # Header + legend chips on same row
        leg_col, _ = st.columns([3, 1])
        with leg_col:
            st.markdown(
                f'<div style="display:flex;align-items:center;gap:12px;'
                f'margin-bottom:6px;flex-wrap:wrap;">'
                f'<span style="font-size:13px;font-weight:600;color:{TEXT};">'
                f'Fleet Reliability — todas las máquinas</span>'
                f'<span style="background:rgba(231,76,60,0.15);border:1px solid {RED};'
                f'border-radius:4px;padding:2px 9px;font-size:10px;color:{RED};">'
                f'🔴 Risk ≥ 1.5× Overdue</span>'
                f'<span style="background:rgba(243,156,18,0.12);border:1px solid #F39C12;'
                f'border-radius:4px;padding:2px 9px;font-size:10px;color:#F39C12;">'
                f'🟡 0.8–1.5× Monitor</span>'
                f'<span style="background:rgba(46,204,113,0.10);border:1px solid {GREEN};'
                f'border-radius:4px;padding:2px 9px;font-size:10px;color:{GREEN};">'
                f'🟢 &lt;0.8× On track</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

        all_risk = (
            mtbf_df.sort_values("risk_ratio", ascending=False)
            [["Name","VSM","Area","MTBF_shifts","MTTR_min",
              "Avail_theoretical","shifts_since_last","risk_ratio","n_failures","eff_sample"]]
            .copy()
        )
        all_risk.columns = ["Máquina","VSM","Área",
                            "MTBF (turnos)","MTTR (min)",
                            "Avail. teórica","Sin falla (turnos)","Risk ×",
                            "Fallas ≥60min","Confianza (ESS)"]
        all_risk["MTBF (turnos)"]      = all_risk["MTBF (turnos)"].apply(lambda v: f"{v:.1f}")
        all_risk["MTTR (min)"]         = all_risk["MTTR (min)"].apply(lambda v: f"{v:.0f}")
        all_risk["Avail. teórica"]     = all_risk["Avail. teórica"].apply(lambda v: f"{v:.1%}")
        all_risk["Sin falla (turnos)"] = all_risk["Sin falla (turnos)"].apply(lambda v: f"{v:.1f}")
        all_risk["Risk ×"]             = all_risk["Risk ×"].apply(lambda v: f"{v:.2f}×")
        all_risk["Confianza (ESS)"]    = all_risk["Confianza (ESS)"].apply(
            lambda v: f"Alta ({v})" if v >= 30 else (f"Media ({v})" if v >= 10 else f"Baja ({v})")
        )

        st.dataframe(all_risk.reset_index(drop=True), use_container_width=True, height=400)
    st.markdown("</div>", unsafe_allow_html=True)

    info_box(
        "📖  CÓMO LEER ESTE PANEL\n\n"
        "Solo se cuentan fallas con duración ≥ 60 min como 'averías reales'. "
        "Los micro-paros (<60 min) ya están en Performance, no en Availability.\n\n"

        "── Ejemplo LT-B1 (peor máquina) ──\n"
        "  MTBF = 1.0 turno · MTTR = 90 min · Sin falla = 0.0 sh · Risk Index = 0×\n"
        "  → Risk 0× porque ACABA de fallar. En cuanto pasen 0.8 turnos volverá a zona amarilla.\n"
        "  Avail. teórica = 8h / (8h + 1.5h) = 83.6 %\n"
        "  Avail. real    = 62.5 % → gap = −21.1 pp (rojo)\n"
        "  Esto significa que más allá de los 90 min de reparación registrados, "
        "se pierden ~1.7 h adicionales por turno en esperas, arranques lentos o paros sin reportar.\n\n"

        "── Ejemplo VMC-G1 (estrella de la planta) ──\n"
        "  MTBF = 83 turnos · MTTR = 155 min · Risk Index alto = lleva muchos turnos sin falla mayor.\n"
        "  Avail. teórica muy alta (>99%) pero cuando falla, la reparación es larga (155 min).\n"
        "  Acción: agendar inspección preventiva antes de que el Risk Index cruce 1.5×.\n\n"

        "── Avail. teórica vs real ──\n"
        "  Verde (+): la máquina supera lo que predice el modelo → el equipo está respondiendo más rápido que el MTTR histórico.\n"
        "  Rojo (−): hay tiempo perdido no capturado en los reportes de paro → investigar causa raíz.\n\n"

        "── Scatter plot ──\n"
        "  Eje X = MTBF (mayor = más confiable). Eje Y = turnos sin falla desde la última avería.\n"
        "  Encima de la diagonal = superó su ciclo histórico → zona de riesgo creciente.\n"
        "  La ★ estrella es la máquina seleccionada en el sidebar."
    )


# ═════════════════════════════════════════════════════════════════════════════
# TAB 4 — PREDICTIVE — PERFORMANCE
# ═════════════════════════════════════════════════════════════════════════════
with tab_perf:

    # ── Load models (cached) ─────────────────────────────────────────────────
    (reg_p, FEAT_P, train_r2,
     mach_enc_p, mach_feat_p, shift_feat_p, prod_feat_p,
     perf_baseline, avg_planned, orders_feat) = train_perf_models(
        _orders=orders, _machines=machines
    )

    SHIFT_MAP  = {"Morning": 0, "Evening": 1, "Night": 2}
    SHIFTS     = ["Morning", "Evening", "Night"]
    DAYS_ES    = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

    # Most common product for selected machine
    top_prod = (orders[orders["MachineID"] == machine_id]["ProductID"]
                .mode())
    top_prod = top_prod.iloc[0] if len(top_prod) > 0 else None

    # ── Header ───────────────────────────────────────────────────────────────
    st.markdown(
        f'<div style="padding:4px 0 14px;">'
        f'<span style="font-size:16px;font-weight:700;color:{ACCENT};">⚡ Predictive Performance</span>'
        f'&nbsp;&nbsp;<span style="font-size:12px;color:{TEXT};opacity:0.55;">'
        f'Máquina: <b style="color:white;">{disp_name}</b>'
        f'&nbsp;·&nbsp;R² entrenamiento: <b style="color:{GREEN};">{train_r2:.1%}</b>'
        f'&nbsp;·&nbsp;{len(orders_feat):,} turnos de entrenamiento'
        f'</span></div>',
        unsafe_allow_html=True,
    )

    # ── Build prediction grid: 7 days × 3 shifts ─────────────────────────────
    mrow_p = mach_enc_p[mach_enc_p["MachineID"] == machine_id]
    grid_rows = []
    for dow_i, day_lbl in enumerate(DAYS_ES):
        for shift in SHIFTS:
            feat = {
                "dow":        dow_i,
                "month":      1,       # simulate January (first week after ref date)
                "is_q3":      0,
                "is_monday":  int(dow_i == 0),
                "is_friday":  int(dow_i == 4),
                "shift_code": SHIFT_MAP[shift],
            }
            for sf in shift_feat_p:
                feat[sf] = int(sf == f"shift_{shift}")
            for c in mach_feat_p:
                feat[c] = float(mrow_p[c].values[0]) if (len(mrow_p) > 0 and c in mrow_p.columns) else 0.0
            for pf in prod_feat_p:
                feat[pf] = 0.0
            if top_prod is not None:
                pk = f"prod_{top_prod}"
                if pk in prod_feat_p:
                    feat[pk] = 1.0
            grid_rows.append({"dow": dow_i, "day": day_lbl, "shift": shift, **feat})

    pred_grid = pd.DataFrame(grid_rows)
    pred_grid["pred_perf"] = reg_p.predict(pred_grid[FEAT_P].fillna(0))

    # Historical mean for context
    hist_merge = (perf_baseline[perf_baseline["MachineID"] == machine_id]
                  [["Shift","dow","hist_perf"]]
                  .rename(columns={"Shift": "shift"}))
    pred_grid = pred_grid.merge(hist_merge, on=["shift","dow"], how="left")

    # ══════════════════════════════════════════════════════════════════════════
    # MODEL C — EVOLUCIÓN TEMPORAL DEL PERFORMANCE
    # ══════════════════════════════════════════════════════════════════════════
    st.markdown(
        f'<div style="font-size:13px;font-weight:600;color:{BLUE};margin-bottom:10px;">'
        f'Model C — Performance Temporal Evolution</div>',
        unsafe_allow_html=True,
    )

    # ── Vista 1: VSM × Year Heatmap ──────────────────────────────────────────
    st.markdown(
        f'<div style="font-size:11px;font-weight:600;color:{TEXT};opacity:0.5;'
        f'margin-bottom:4px;text-transform:uppercase;letter-spacing:0.6px;">'
        f'Performance by VSM · Annual Evolution</div>',
        unsafe_allow_html=True,
    )

    vsm_year  = (orders.groupby(["VSM", "Year"])["Performance"]
                 .mean().reset_index())
    vsm_pivot = vsm_year.pivot(index="VSM", columns="Year", values="Performance")
    vsm_pivot = vsm_pivot.reindex(sorted(vsm_pivot.columns), axis=1)

    col_v1a, col_v1b = st.columns([2.2, 1.8])
    with col_v1a:
        years = list(vsm_pivot.columns)
        vsms  = list(vsm_pivot.index)

        fig_vsm = go.Figure(go.Heatmap(
            z=vsm_pivot.values,
            x=[str(y) for y in years],
            y=vsms,
            colorscale=[
                [0.00, "#7B1A14"],
                [0.35, "#E74C3C"],
                [0.60, "#F39C12"],
                [0.80, "#2ECC71"],
                [1.00, "#1ABC9C"],
            ],
            zmin=0.68, zmax=0.92,
            text=[[f"{v:.1%}" for v in row] for row in vsm_pivot.values],
            texttemplate="%{text}",
            textfont=dict(size=14, color="white"),
            hovertemplate="<b>%{y} · %{x}</b><br>Performance: %{z:.1%}<extra></extra>",
            showscale=True,
            colorbar=dict(
                tickformat=".0%", thickness=10, len=0.75,
                title=dict(text="Perf.", side="right"),
                tickfont=dict(size=9),
            ),
        ))
        fig_vsm.update_layout(
            xaxis=dict(title="", tickfont=dict(size=12)),
            yaxis=dict(title=""),
            plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
            height=215, margin=dict(l=10, r=70, t=10, b=20),
        )
        st.plotly_chart(fig_vsm, use_container_width=True)

    with col_v1b:
        if len(years) >= 2:
            st.markdown(
                f'<div style="font-size:11px;font-weight:600;color:{TEXT};'
                f'opacity:0.65;margin-bottom:8px;text-transform:uppercase;'
                f'letter-spacing:0.6px;">Δ {years[0]} → {years[-1]}</div>',
                unsafe_allow_html=True,
            )
            for vsm in vsms:
                v0 = vsm_pivot.loc[vsm, years[0]]  if years[0]  in vsm_pivot.columns else None
                v1 = vsm_pivot.loc[vsm, years[-1]] if years[-1] in vsm_pivot.columns else None
                if v0 is None or v1 is None or pd.isna(v0) or pd.isna(v1):
                    continue
                delta    = v1 - v0
                col_d    = GREEN if delta >= 0 else RED
                arrow    = "▲" if delta >= 0 else "▼"
                trend_lbl = "Improving" if delta >= 0.01 else ("Stable" if abs(delta) < 0.01 else "Declining")
                st.markdown(
                    f'<div style="background:rgba(0,0,0,0.2);border-left:3px solid {col_d};'
                    f'border-radius:6px;padding:8px 12px;margin-bottom:7px;">'
                    f'<div style="font-size:12px;font-weight:600;color:{TEXT};opacity:0.75;">{vsm}</div>'
                    f'<div style="font-size:19px;font-weight:700;color:{col_d};">'
                    f'{arrow} {abs(delta):.1%}</div>'
                    f'<div style="font-size:10px;color:{TEXT};opacity:0.5;">'
                    f'{v0:.1%} → {v1:.1%} &nbsp;·&nbsp; {trend_lbl}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

    # ── Vista 2: Monthly Trend by Area (36 months) ───────────────────────────
    st.markdown(
        f'<div style="font-size:11px;font-weight:600;color:{TEXT};opacity:0.5;'
        f'margin:16px 0 4px;text-transform:uppercase;letter-spacing:0.6px;">'
        f'Monthly Deviation from Area Mean · Jan 2022 – Dec 2024</div>',
        unsafe_allow_html=True,
    )

    ord_area         = orders.copy()
    ord_area["Area"] = ord_area["MachineID"].map(AREA_MAP)
    ord_area["YM"]   = ord_area["Date"].dt.to_period("M").astype(str)
    area_monthly     = (
        ord_area.groupby(["Area", "YM"])["Performance"]
        .mean().reset_index().sort_values("YM")
    )
    # Subtract each area's own 3-year mean → isolates area-specific dynamics
    area_means       = area_monthly.groupby("Area")["Performance"].transform("mean")
    area_monthly["dev"] = area_monthly["Performance"] - area_means

    AREA_COLORS = {"Machining": BLUE, "Painting": TEAL, "Assembly": ACCENT}

    fig_area = go.Figure()
    for aname in ["Machining", "Painting", "Assembly"]:
        adf  = area_monthly[area_monthly["Area"] == aname].copy()
        mean = adf["Performance"].mean()          # for hover tooltip
        fig_area.add_trace(go.Scatter(
            x=adf["YM"],
            y=adf["dev"],
            name=f"{aname} (avg {mean:.1%})",
            mode="lines",
            line=dict(color=AREA_COLORS.get(aname, TEXT), width=2.2),
            customdata=adf["Performance"],
            hovertemplate=(
                f"<b>{aname}</b><br>%{{x}}<br>"
                "Deviation: <b>%{y:+.1%}</b><br>"
                "Actual: %{customdata:.1%}<extra></extra>"
            ),
        ))

    # Zero line = each area's own average
    fig_area.add_hline(
        y=0, line_dash="dash", line_color="rgba(255,255,255,0.25)", line_width=1,
    )
    fig_area.add_annotation(
        text="Area avg", xref="paper", yref="y",
        x=0.01, y=0.004, showarrow=False,
        font=dict(size=9, color="rgba(255,255,255,0.35)"),
    )

    # Find y-range symmetrically
    max_dev = area_monthly["dev"].abs().max() * 1.4
    fig_area.update_layout(
        xaxis=dict(title="", tickangle=-45, tickfont=dict(size=9), showgrid=False),
        yaxis=dict(
            title="Deviation from area avg",
            tickformat="+.1%",
            range=[-max_dev, max_dev],
            gridcolor="rgba(255,255,255,0.06)",
            zeroline=False,
        ),
        legend=dict(orientation="h", y=1.12, x=0.0, font=dict(size=10)),
        plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
        height=275, margin=dict(l=10, r=20, t=30, b=60),
    )
    st.plotly_chart(fig_area, use_container_width=True)

    # ── Vista 3: Pre-PM Degradation Curve (selected machine) ─────────────────
    st.markdown(
        f'<div style="font-size:11px;font-weight:600;color:{TEXT};opacity:0.5;'
        f'margin:16px 0 4px;text-transform:uppercase;letter-spacing:0.6px;">'
        f'Pre-PM Degradation Curve · {disp_name}</div>',
        unsafe_allow_html=True,
    )

    pm_ev = events[(events["MachineID"] == machine_id) & events["IsPlanned"]].copy()
    pm_ev["StartDateTime"] = pd.to_datetime(pm_ev["StartDateTime"])
    pm_ev = (pm_ev.sort_values("StartDateTime")
             [["StartDateTime"]].rename(columns={"StartDateTime": "pm_date"}))

    mach_ord = (orders[orders["MachineID"] == machine_id]
                [["StartDateTime", "Performance"]]
                .dropna().sort_values("StartDateTime"))

    col_c1, col_c2 = st.columns([2.5, 1.5])

    with col_c1:
        if len(pm_ev) >= 3 and len(mach_ord) >= 20:
            deg_df = pd.merge_asof(
                mach_ord, pm_ev,
                left_on="StartDateTime", right_on="pm_date",
                direction="backward",
            )
            deg_df = deg_df.dropna(subset=["pm_date"])
            deg_df["days_since_pm"] = (
                (deg_df["StartDateTime"] - deg_df["pm_date"])
                .dt.total_seconds() / 86400
            )
            deg_df = deg_df[
                (deg_df["days_since_pm"] >= 0) & (deg_df["days_since_pm"] <= 120)
            ]

            BINS   = [0, 7, 14, 21, 30, 45, 60, 90, 120]
            LABELS = ["0–7d", "7–14d", "14–21d", "21–30d",
                      "30–45d", "45–60d", "60–90d", "90–120d"]
            deg_df["bin"] = pd.cut(
                deg_df["days_since_pm"], bins=BINS, labels=LABELS, right=False
            )
            deg_agg = (
                deg_df.groupby("bin", observed=True)["Performance"]
                .agg(mean_perf="mean", n="count")
                .reset_index().dropna(subset=["mean_perf"])
            )

            bar_cols = [
                GREEN if v >= oee_tgt else ("#F39C12" if v >= 0.75 else RED)
                for v in deg_agg["mean_perf"]
            ]

            fig_deg = go.Figure()
            fig_deg.add_trace(go.Bar(
                x=deg_agg["bin"].astype(str),
                y=deg_agg["mean_perf"],
                marker_color=bar_cols,
                text=[f"{v:.1%}" for v in deg_agg["mean_perf"]],
                textposition="inside",
                textfont=dict(size=11, color="white"),
                hovertemplate=(
                    "<b>%{x}</b><br>Performance: %{y:.1%}"
                    "<br>Turnos: %{customdata}<extra></extra>"
                ),
                customdata=deg_agg["n"],
            ))
            fig_deg.add_hline(
                y=oee_tgt, line_dash="dot", line_color=GREEN, line_width=1,
                annotation_text=f"Target {oee_tgt:.0%}",
                annotation_font=dict(size=9, color=GREEN),
                annotation_position="top right",
            )
            fig_deg.update_layout(
                xaxis=dict(title="Days Since Last PM",
                           tickfont=dict(size=10), showgrid=False),
                yaxis=dict(
                    title="Avg. Performance", tickformat=".0%",
                    range=[max(0.50, deg_agg["mean_perf"].min() - 0.06), 1.0],
                    gridcolor="rgba(255,255,255,0.06)",
                ),
                plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
                height=265, margin=dict(l=10, r=20, t=15, b=40),
            )
            st.plotly_chart(fig_deg, use_container_width=True)

            if len(deg_agg) >= 2:
                perf_early = float(deg_agg.iloc[0]["mean_perf"])
                perf_late  = float(deg_agg.iloc[-1]["mean_perf"])
                decay      = perf_early - perf_late
                col_decay  = RED if decay > 0.02 else (GREEN if decay <= 0 else TEXT)
                worst_bin  = str(deg_agg.loc[deg_agg["mean_perf"].idxmin(), "bin"])
                st.markdown(
                    f'<div style="background:rgba(0,0,0,0.15);border-radius:6px;'
                    f'padding:8px 12px;font-size:11px;color:{TEXT};margin-top:-6px;">'
                    f'Cumulative degradation: '
                    f'<b style="color:{col_decay};">{decay:+.1%}</b> from 0–7d to end '
                    f'· Worst slot: '
                    f'<b style="color:{RED};">{worst_bin}</b>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.info(
                f"Need ≥3 PMs and ≥20 orders for {disp_name} "
                f"to plot the degradation curve."
            )

    with col_c2:
        pm_count = len(pm_ev)
        if pm_count > 0:
            pm_gap_d = None
            if pm_count >= 2:
                pm_gaps  = pm_ev["pm_date"].diff().dt.total_seconds().dropna() / 86400
                pm_gap_d = float(pm_gaps.mean())

            st.markdown(
                f'<div style="font-size:11px;font-weight:600;color:{TEXT};'
                f'opacity:0.65;margin-bottom:8px;text-transform:uppercase;'
                f'letter-spacing:0.6px;">PM Summary</div>',
                unsafe_allow_html=True,
            )
            kv_rows = [
                ("PMs Executed (3 yrs)", f"{pm_count}"),
                ("Avg. PM Interval",
                 f"{pm_gap_d:.0f} days" if pm_gap_d is not None else "—"),
                ("Last PM",
                 pm_ev["pm_date"].max().strftime("%b %Y")),
            ]
            for lbl, val in kv_rows:
                st.markdown(
                    f'<div style="background:rgba(0,0,0,0.2);border-radius:5px;'
                    f'padding:7px 10px;margin-bottom:5px;">'
                    f'<div style="font-size:10px;color:{TEXT};opacity:0.55;">{lbl}</div>'
                    f'<div style="font-size:16px;font-weight:700;color:white;">{val}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )

            if pm_gap_d is not None:
                ok_pm    = pm_gap_d <= 30
                rec_txt  = "✅ Adequate frequency" if ok_pm else "⚠️ Increase PM frequency"
                col_rec  = GREEN if ok_pm else "#F39C12"
                st.markdown(
                    f'<div style="background:rgba(0,0,0,0.2);border-left:3px solid {col_rec};'
                    f'border-radius:5px;padding:8px 10px;margin-top:6px;">'
                    f'<div style="font-size:11px;font-weight:600;color:{col_rec};">'
                    f'{rec_txt}</div>'
                    f'</div>',
                    unsafe_allow_html=True,
                )
        else:
            st.markdown(
                f'<div style="color:{TEXT};opacity:0.5;font-size:11px;">'
                f'No PMs recorded for {disp_name}.</div>',
                unsafe_allow_html=True,
            )

    info_box(
        "Model C shows Performance temporal evolution from three angles: "
        "(1) VSM × Year heatmap reveals multi-year trends by value stream — "
        "Alpha improving, Beta in sustained decline; "
        "(2) monthly trend by Area captures seasonality (Q3 critical in Painting) "
        "and structural divergence across Machining, Painting, and Assembly; "
        "(3) the pre-PM degradation curve shows how Performance drops as more days pass "
        "since the last preventive maintenance, justifying the optimal PM frequency "
        "for the selected machine."
    )

    st.markdown("<hr style='border-color:rgba(255,255,255,0.08);margin:20px 0;'>",
                unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════════════════
    # MODEL D — WEEKLY PRODUCTION FORECAST
    # ══════════════════════════════════════════════════════════════════════════
    st.markdown(
        f'<div style="font-size:13px;font-weight:600;color:{TEAL};margin-bottom:6px;">'
        f'Model D — Weekly Production Forecast</div>',
        unsafe_allow_html=True,
    )

    # Average planned qty per shift for selected machine
    ap = avg_planned[avg_planned["MachineID"] == machine_id].set_index("Shift")["avg_planned"].to_dict()

    # Build daily forecast: 7 days × 3 shifts
    daily_rows = []
    for dow_i, day_lbl in enumerate(DAYS_ES):
        day_planned  = 0.0
        day_expected = 0.0
        for shift in SHIFTS:
            planned_qty  = ap.get(shift, 0.0)
            pred_perf    = float(pred_grid[(pred_grid["dow"] == dow_i) &
                                           (pred_grid["shift"] == shift)]["pred_perf"].values[0])
            expected_qty = planned_qty * pred_perf
            day_planned  += planned_qty
            day_expected += expected_qty
        daily_rows.append({
            "day": day_lbl, "dow": dow_i,
            "planned": round(day_planned),
            "expected": round(day_expected),
            "gap": round(day_expected - day_planned),
            "pct": day_expected / day_planned if day_planned > 0 else 1.0,
        })

    daily_df = pd.DataFrame(daily_rows)
    week_planned  = int(daily_df["planned"].sum())
    week_expected = int(daily_df["expected"].sum())
    week_gap      = week_expected - week_planned
    week_pct      = week_expected / week_planned if week_planned > 0 else 1.0
    gap_color     = GREEN if week_gap >= 0 else (RED if week_pct < 0.90 else "#F39C12")

    # KPI row
    kc1, kc2, kc3, kc4 = st.columns(4)
    for col_, label, value, color in [
        (kc1, "Planned (Week)",    f"{week_planned:,} units",  TEXT),
        (kc2, "Expected (Week)",   f"{week_expected:,} units", gap_color),
        (kc3, "Gap",               f"{week_gap:+,} units",     gap_color),
        (kc4, "Est. Compliance",   f"{week_pct:.1%}",          gap_color),
    ]:
        col_.markdown(
            f'<div style="background:{CARD};border-radius:7px;padding:12px 14px;'
            f'border-top:3px solid {color if color != TEXT else ACCENT};">'
            f'<div style="font-size:10px;opacity:0.5;text-transform:uppercase;'
            f'letter-spacing:0.5px;margin-bottom:4px;">{label}</div>'
            f'<div style="font-size:20px;font-weight:700;color:{color};">{value}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)

    col_d1, col_d2 = st.columns([3, 2])

    with col_d1:
        bar_colors_plan = [BLUE] * 7
        bar_colors_exp  = [
            GREEN if r["pct"] >= 1.0 else (RED if r["pct"] < 0.90 else "#F39C12")
            for _, r in daily_df.iterrows()
        ]

        fig_week = go.Figure()
        fig_week.add_trace(go.Bar(
            name="Planned",
            x=daily_df["day"], y=daily_df["planned"],
            marker_color="rgba(76,155,232,0.35)",
            marker_line=dict(color=BLUE, width=1.5),
        ))
        fig_week.add_trace(go.Bar(
            name="Expected",
            x=daily_df["day"], y=daily_df["expected"],
            marker_color=bar_colors_exp,
            text=[f"{r['pct']:.0%}" for _, r in daily_df.iterrows()],
            textposition="outside",
            textfont=dict(size=10),
        ))
        fig_week.update_layout(
            title=f"Expected vs Planned Units per Day — {disp_name}",
            barmode="group",
            xaxis=dict(title=""),
            yaxis=dict(title="Units"),
            plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
            height=320, margin=dict(l=50, r=20, t=50, b=30),
            legend=dict(orientation="h", y=-0.18),
        )
        st.plotly_chart(fig_week, use_container_width=True)

    with col_d2:
        # Fleet view: expected weekly compliance per machine
        fleet_rows = []
        for mid in orders["MachineID"].unique():
            mrow_f = mach_enc_p[mach_enc_p["MachineID"] == mid]
            if len(mrow_f) == 0:
                continue
            ap_f   = avg_planned[avg_planned["MachineID"] == mid].set_index("Shift")["avg_planned"].to_dict()
            tp_f   = orders[orders["MachineID"] == mid]["ProductID"].mode()
            tp_f   = tp_f.iloc[0] if len(tp_f) > 0 else None
            f_rows = []
            for dow_i in range(7):
                for shift in SHIFTS:
                    feat_f = {
                        "dow": dow_i, "month": 1, "is_q3": 0,
                        "is_monday": int(dow_i == 0), "is_friday": int(dow_i == 4),
                        "shift_code": SHIFT_MAP[shift],
                    }
                    for sf in shift_feat_p:
                        feat_f[sf] = int(sf == f"shift_{shift}")
                    for c in mach_feat_p:
                        feat_f[c] = float(mrow_f[c].values[0]) if c in mrow_f.columns else 0.0
                    for pf in prod_feat_p:
                        feat_f[pf] = 0.0
                    if tp_f is not None:
                        pk = f"prod_{tp_f}"
                        if pk in prod_feat_p:
                            feat_f[pk] = 1.0
                    planned_f  = ap_f.get(shift, 0.0)
                    pred_f     = float(reg_p.predict(pd.DataFrame([feat_f])[FEAT_P].fillna(0))[0])
                    f_rows.append(planned_f * pred_f)
            total_exp  = sum(f_rows)
            total_plan = sum(float(ap_f.get(s, 0.0)) for s in SHIFTS) * 7
            fleet_rows.append({
                "Machine": DISPLAY_NAME.get(mid, mid),
                "VSM":     VSM_MAP.get(mid, ""),
                "Cumpl.":  total_exp / total_plan if total_plan > 0 else 1.0,
                "Brecha":  int(total_exp - total_plan),
            })

        fleet_perf = (pd.DataFrame(fleet_rows)
                        .sort_values("Cumpl.")
                        .reset_index(drop=True))
        fleet_perf["Compl. %"] = fleet_perf["Cumpl."].apply(lambda v: f"{v:.1%}")
        fleet_perf["Gap"]      = fleet_perf["Brecha"].apply(lambda v: f"{v:+,}")

        st.markdown(
            f'<div style="font-size:11px;font-weight:600;color:{TEXT};opacity:0.65;'
            f'margin-bottom:6px;text-transform:uppercase;letter-spacing:0.5px;">'
            f'Est. Weekly Compliance — Full Fleet</div>',
            unsafe_allow_html=True,
        )
        st.dataframe(
            fleet_perf[["Machine","VSM","Compl. %","Gap"]].reset_index(drop=True),
            use_container_width=True, height=310,
        )

    info_box(
        "📖  HOW TO READ THE FORECAST\n\n"
        "The model predicts the expected Performance for each shift of the coming week. "
        "Multiplied by planned units per shift, you get the units statistically expected "
        "to be produced if Performance follows its historical pattern.\n\n"
        "Example: if Night·Wednesday has a historical Performance of 78% "
        "and the plan is 120 units → 94 units are expected. The gap of 26 units "
        "must be recovered in another shift or by adjusting the plan.\n\n"
        "Bar color legend:\n"
        "  🟢 Green ≥ 100% — shift will meet or exceed the plan\n"
        "  🟡 Yellow 90–100% — moderate risk, monitor closely\n"
        "  🔴 Red < 90% — significant deficit, consider overtime or reallocation\n\n"
        "The fleet table ranks machines from worst to best estimated compliance. "
        "Top rows (worst) are candidates for proactive intervention before the week begins."
    )


# ═════════════════════════════════════════════════════════════════════════════
# TAB 5 — QUALITY INTELLIGENCE
# ═════════════════════════════════════════════════════════════════════════════
with tab_qual:

    (reg_q, FEAT_Q, qual_r2,
     mach_enc_q, mach_feat_q, shift_feat_q, prod_feat_q,
     mach_fpy, shift_fpy, prod_fpy, orders_q) = train_qual_models(
        _orders=orders, _machines=machines
    )

    SHIFT_Q   = ["Morning", "Evening", "Night"]
    SHIFT_CLR = {"Morning": BLUE, "Evening": TEAL, "Night": "#E67E22"}

    # ── Header ───────────────────────────────────────────────────────────────
    st.markdown(
        f'<div style="padding:4px 0 14px;">'
        f'<span style="font-size:16px;font-weight:700;color:{ACCENT};">⭐ Quality Intelligence</span>'
        f'&nbsp;&nbsp;<span style="font-size:12px;color:{TEXT};opacity:0.55;">'
        f'Machine: <b style="color:white;">{disp_name}</b>'
        f'&nbsp;·&nbsp;R² model: <b style="color:{GREEN};">{qual_r2:.1%}</b>'
        f'&nbsp;·&nbsp;{len(orders_q):,} shifts trained'
        f'</span></div>',
        unsafe_allow_html=True,
    )

    # ══════════════════════════════════════════════════════════════════════════
    # MODEL E — FLEET QUALITY SNAPSHOT
    # ══════════════════════════════════════════════════════════════════════════
    st.markdown(
        f'<div style="font-size:13px;font-weight:600;color:{BLUE};margin-bottom:10px;">'
        f'Model E — Fleet Quality Snapshot</div>',
        unsafe_allow_html=True,
    )

    # Fleet-level KPIs
    fleet_scrap  = int(mach_fpy["scrap_units"].sum())
    fleet_actual = int(mach_fpy["actual_units"].sum())
    fleet_fpy    = fleet_scrap / fleet_actual if fleet_actual > 0 else 0
    night_dr     = float(orders_q[orders_q["Shift"] == "Night"]
                         .apply(lambda d: d["ScrapQty"] / d["ActualQty"] if d["ActualQty"] > 0 else 0, axis=1).mean())
    day_dr       = float(orders_q[orders_q["Shift"] != "Night"]
                         .apply(lambda d: d["ScrapQty"] / d["ActualQty"] if d["ActualQty"] > 0 else 0, axis=1).mean())
    worst_mach   = mach_fpy.sort_values("defect_rate", ascending=False).iloc[0]
    sel_fpy      = float(mach_fpy[mach_fpy["MachineID"] == machine_id]["fpy"].values[0]) if machine_id in mach_fpy["MachineID"].values else 0

    # VSM-level FPY
    mach_fpy["VSM"] = mach_fpy["MachineID"].map(VSM_MAP)
    vsm_fpy = (
        mach_fpy.groupby("VSM")
        .apply(lambda d: d["scrap_units"].sum() / d["actual_units"].sum(), include_groups=False)
        .reset_index(name="defect_rate")
        .sort_values("VSM")
    )
    VSM_COLORS_Q = {"Alpha": BLUE, "Beta": "#E74C3C", "Gamma": TEAL}

    # ── Row 1: VSM FPY cards ────────────────────────────────────────────────
    st.markdown(
        f'<div style="font-size:10px;font-weight:600;color:{TEXT};opacity:0.4;'
        f'text-transform:uppercase;letter-spacing:0.6px;margin-bottom:4px;">'
        f'First Pass Yield by Value Stream</div>',
        unsafe_allow_html=True,
    )
    vsm_cols = st.columns(len(vsm_fpy))
    for col_, (_, vrow) in zip(vsm_cols, vsm_fpy.iterrows()):
        vdr       = float(vrow["defect_rate"])
        vfpy      = 1 - vdr
        vclr      = VSM_COLORS_Q.get(vrow["VSM"], TEXT)
        vsm_scrap = int(mach_fpy[mach_fpy["VSM"] == vrow["VSM"]]["scrap_units"].sum())
        col_.markdown(
            f'<div style="background:{CARD};border-radius:7px;padding:12px 14px;'
            f'border-top:3px solid {vclr};margin-bottom:8px;">'
            f'<div style="font-size:10px;opacity:0.5;text-transform:uppercase;'
            f'letter-spacing:0.5px;margin-bottom:4px;">VSM {vrow["VSM"]}</div>'
            f'<div style="font-size:22px;font-weight:700;color:{vclr};">{vfpy:.2%}</div>'
            f'<div style="font-size:10px;color:{TEXT};opacity:0.45;margin-top:2px;">'
            f'{vsm_scrap:,} scrap units / 3 yrs</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    # ── Row 2: Operational KPIs ─────────────────────────────────────────────
    st.markdown(
        f'<div style="font-size:10px;font-weight:600;color:{TEXT};opacity:0.4;'
        f'text-transform:uppercase;letter-spacing:0.6px;margin-bottom:4px;">'
        f'Operational Indicators</div>',
        unsafe_allow_html=True,
    )
    kq1, kq2, kq3 = st.columns(3)
    for col_, lbl, val, clr, sub in [
        (kq1, f"{disp_name} FPY",  f"{sel_fpy:.2%}",
         GREEN if sel_fpy >= 0.92 else (RED if sel_fpy < 0.85 else "#F39C12"),
         f"Plant avg {1-fleet_fpy:.1%}"),
        (kq2, "Night vs Day Gap",  f"{night_dr - day_dr:+.1%}",
         RED if night_dr - day_dr > 0.01 else GREEN,
         f"Night {night_dr:.1%}  ·  Day {day_dr:.1%} defect rate"),
        (kq3, "Worst Machine",     DISPLAY_NAME.get(worst_mach["MachineID"], worst_mach["MachineID"]),
         RED,
         f"{worst_mach['defect_rate']:.1%} defect rate"),
    ]:
        col_.markdown(
            f'<div style="background:{CARD};border-radius:7px;padding:12px 14px;'
            f'border-top:3px solid {clr};">'
            f'<div style="font-size:10px;opacity:0.5;text-transform:uppercase;'
            f'letter-spacing:0.5px;margin-bottom:4px;">{lbl}</div>'
            f'<div style="font-size:20px;font-weight:700;color:{clr};">{val}</div>'
            f'<div style="font-size:10px;color:{TEXT};opacity:0.45;margin-top:2px;">{sub}</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)

    col_e1, col_e2 = st.columns([3, 2])

    with col_e1:
        # Ranked bar chart: defect rate by machine (worst → best)
        mfpy_sorted = (
            mach_fpy.sort_values("defect_rate", ascending=False)
            .assign(label=lambda d: d["MachineID"].map(lambda x: DISPLAY_NAME.get(x, x)))
        )
        bar_clrs = [
            RED if r["defect_rate"] > 0.10 else
            ("#F39C12" if r["defect_rate"] > 0.07 else GREEN)
            for _, r in mfpy_sorted.iterrows()
        ]
        # Highlight selected machine
        bar_clrs_hl = [
            ACCENT if mfpy_sorted.iloc[i]["MachineID"] == machine_id else bar_clrs[i]
            for i in range(len(mfpy_sorted))
        ]

        fig_fpy = go.Figure(go.Bar(
            x=mfpy_sorted["label"],
            y=mfpy_sorted["defect_rate"],
            marker_color=bar_clrs_hl,
            text=[f"{v:.1%}" for v in mfpy_sorted["defect_rate"]],
            textposition="outside",
            textfont=dict(size=9),
            hovertemplate="<b>%{x}</b><br>Defect rate: %{y:.2%}<br>Scrap units: %{customdata:,}<extra></extra>",
            customdata=mfpy_sorted["scrap_units"],
        ))
        fig_fpy.add_hline(
            y=fleet_fpy, line_dash="dot", line_color="rgba(255,255,255,0.4)", line_width=1,
            annotation_text=f"Fleet avg {fleet_fpy:.1%}",
            annotation_font=dict(size=9, color=TEXT),
            annotation_position="top right",
        )
        fig_fpy.update_layout(
            title=f"Defect Rate by Machine — Fleet Ranking  (★ = {disp_name})",
            xaxis=dict(title="", tickangle=-45, tickfont=dict(size=9)),
            yaxis=dict(title="Defect Rate", tickformat=".0%",
                       range=[0, mfpy_sorted["defect_rate"].max() * 1.25],
                       gridcolor="rgba(255,255,255,0.06)"),
            plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
            height=320, margin=dict(l=10, r=20, t=45, b=80),
        )
        st.plotly_chart(fig_fpy, use_container_width=True)

    with col_e2:
        # Monthly fleet defect rate trend
        orders_q["YM"] = pd.to_datetime(orders_q["Date"]).dt.to_period("M").astype(str)
        monthly_dr = (
            orders_q.groupby("YM")
            .apply(lambda d: d["ScrapQty"].sum() / d["ActualQty"].sum(), include_groups=False)
            .reset_index(name="defect_rate")
            .sort_values("YM")
        )

        fig_trend = go.Figure()
        fig_trend.add_trace(go.Scatter(
            x=monthly_dr["YM"],
            y=monthly_dr["defect_rate"],
            mode="lines+markers",
            line=dict(color=ACCENT, width=2),
            marker=dict(size=4),
            fill="tozeroy",
            fillcolor="rgba(255,165,0,0.08)",
            hovertemplate="%{x}: %{y:.2%}<extra></extra>",
            name="Fleet defect rate",
        ))
        fig_trend.add_hline(
            y=fleet_fpy, line_dash="dot", line_color="rgba(255,255,255,0.3)", line_width=1,
        )
        fig_trend.update_layout(
            title="Fleet Defect Rate · Monthly Trend",
            xaxis=dict(title="", tickangle=-45, tickfont=dict(size=8), showgrid=False),
            yaxis=dict(title="Defect Rate", tickformat=".1%",
                       gridcolor="rgba(255,255,255,0.06)"),
            showlegend=False,
            plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
            height=320, margin=dict(l=10, r=10, t=45, b=80),
        )
        st.plotly_chart(fig_trend, use_container_width=True)

    info_box(
        "Model E answers WHERE scrap is concentrated and HOW it trends over time. "
        "The bar chart ranks all 35 machines from worst to best defect rate — red bars exceed 10% scrap, "
        "orange is above fleet average, green is in control. The highlighted bar (★) is the selected machine. "
        "The monthly trend reveals whether quality is improving plant-wide or deteriorating."
    )

    st.markdown("<hr style='border-color:rgba(255,255,255,0.08);margin:20px 0;'>",
                unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════════════════
    # MODEL F — SPEED vs QUALITY TRADEOFF + PRODUCT RISK
    # ══════════════════════════════════════════════════════════════════════════
    st.markdown(
        f'<div style="font-size:13px;font-weight:600;color:{TEAL};margin-bottom:10px;">'
        f'Model F — Speed vs Quality Tradeoff</div>',
        unsafe_allow_html=True,
    )

    col_f1, col_f2 = st.columns([2.2, 1.8])

    with col_f1:
        # Build per-machine summary: Performance mean, Quality mean, scrap volume, area
        # Area not in orders_q (one-hot encoded) — resolve via AREA_MAP
        mach_summary = (
            orders_q.groupby("MachineID")
            .agg(
                perf=("Performance", "mean"),
                qual=("Quality",     "mean"),
                scrap=("ScrapQty",   "sum"),
            )
            .reset_index()
            .assign(
                area=lambda d: d["MachineID"].map(AREA_MAP),
                label=lambda d: d["MachineID"].map(lambda x: DISPLAY_NAME.get(x, x)),
            )
        )

        AREA_CLR_Q = {"Machining": BLUE, "Painting": TEAL, "Assembly": ACCENT}
        perf_tgt_q = 0.85
        qual_tgt_q = 0.92

        fig_scatter = go.Figure()
        for aname in ["Machining", "Painting", "Assembly"]:
            sub = mach_summary[mach_summary["area"] == aname]
            # highlight selected machine
            is_sel = sub["MachineID"] == machine_id
            fig_scatter.add_trace(go.Scatter(
                x=sub["perf"],
                y=sub["qual"],
                mode="markers+text",
                name=aname,
                marker=dict(
                    size=(sub["scrap"] / sub["scrap"].max() * 28 + 8).clip(8, 36),
                    color=AREA_CLR_Q.get(aname, TEXT),
                    line=dict(
                        color=[ACCENT if m == machine_id else "rgba(0,0,0,0)"
                               for m in sub["MachineID"]],
                        width=[3 if m == machine_id else 0 for m in sub["MachineID"]],
                    ),
                    opacity=0.85,
                ),
                text=sub["label"],
                textposition="top center",
                textfont=dict(size=8),
                hovertemplate=(
                    "<b>%{text}</b><br>"
                    "Performance: %{x:.1%}<br>"
                    "Quality (FPY): %{y:.1%}<br>"
                    "Scrap units: %{customdata:,}<extra></extra>"
                ),
                customdata=sub["scrap"],
            ))

        # Quadrant lines
        fig_scatter.add_vline(x=perf_tgt_q, line_dash="dot",
                              line_color="rgba(255,255,255,0.2)", line_width=1)
        fig_scatter.add_hline(y=qual_tgt_q, line_dash="dot",
                              line_color="rgba(255,255,255,0.2)", line_width=1)
        # Quadrant labels
        for txt, ax, ay, clr in [
            ("🏆 Fast & Clean",    0.93, 0.97, GREEN),
            ("⚠️ Fast & Dirty",    0.93, 0.87, "#F39C12"),
            ("🐢 Slow & Clean",    0.72, 0.97, BLUE),
            ("🔴 Slow & Dirty",    0.72, 0.87, RED),
        ]:
            fig_scatter.add_annotation(
                x=ax, y=ay, text=txt, showarrow=False,
                font=dict(size=9, color=clr),
                bgcolor="rgba(0,0,0,0.35)", borderpad=3,
            )

        fig_scatter.update_layout(
            title="Speed vs Quality — Machine Scatter  (bubble size = scrap volume)",
            xaxis=dict(title="Performance (Speed)", tickformat=".0%",
                       range=[0.65, 1.02], showgrid=False),
            yaxis=dict(title="Quality (FPY)", tickformat=".0%",
                       range=[0.78, 1.02], gridcolor="rgba(255,255,255,0.06)"),
            legend=dict(orientation="h", y=1.12, font=dict(size=10)),
            plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
            height=380, margin=dict(l=10, r=20, t=50, b=30),
        )
        st.plotly_chart(fig_scatter, use_container_width=True)

    with col_f2:
        # Shift quality comparison for selected machine
        st.markdown(
            f'<div style="font-size:11px;font-weight:600;color:{TEXT};opacity:0.65;'
            f'margin-bottom:8px;text-transform:uppercase;letter-spacing:0.6px;">'
            f'FPY by Shift · {disp_name}</div>',
            unsafe_allow_html=True,
        )
        sel_shift_fpy = shift_fpy[shift_fpy["MachineID"] == machine_id]
        for _, sr in sel_shift_fpy.sort_values("fpy").iterrows():
            fpy_v  = float(sr["fpy"])
            scr_v  = int(sr["scrap"])
            clr_s  = GREEN if fpy_v >= 0.95 else ("#F39C12" if fpy_v >= 0.90 else RED)
            st.markdown(
                f'<div style="background:rgba(0,0,0,0.2);border-left:3px solid {clr_s};'
                f'border-radius:6px;padding:9px 12px;margin-bottom:7px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                f'<span style="font-size:12px;font-weight:600;color:white;">{sr["Shift"]}</span>'
                f'<span style="font-size:18px;font-weight:700;color:{clr_s};">{fpy_v:.1%}</span>'
                f'</div>'
                f'<div style="font-size:10px;color:{TEXT};opacity:0.5;margin-top:2px;">'
                f'{scr_v:,} scrap units accumulated</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        st.markdown("<br>", unsafe_allow_html=True)

        # Worst products on selected machine
        st.markdown(
            f'<div style="font-size:11px;font-weight:600;color:{TEXT};opacity:0.65;'
            f'margin-bottom:8px;text-transform:uppercase;letter-spacing:0.6px;">'
            f'Riskiest Products · {disp_name}</div>',
            unsafe_allow_html=True,
        )
        sel_prod = (
            prod_fpy[prod_fpy["MachineID"] == machine_id]
            .merge(orders[["ProductID","ProductName"]].drop_duplicates(), on="ProductID", how="left")
            .sort_values("defect_rate", ascending=False)
            .head(4)
        )
        for _, pr in sel_prod.iterrows():
            dr_v  = float(pr["defect_rate"])
            clr_p = RED if dr_v > 0.10 else ("#F39C12" if dr_v > 0.06 else GREEN)
            pname = str(pr.get("ProductName", pr["ProductID"]))[:22]
            st.markdown(
                f'<div style="background:rgba(0,0,0,0.2);border-radius:5px;'
                f'padding:7px 10px;margin-bottom:5px;display:flex;'
                f'justify-content:space-between;align-items:center;">'
                f'<span style="font-size:10px;color:{TEXT};opacity:0.75;">{pname}</span>'
                f'<span style="font-size:13px;font-weight:700;color:{clr_p};">{dr_v:.1%}</span>'
                f'</div>',
                unsafe_allow_html=True,
            )

    info_box(
        "Model F answers WHY quality varies. The scatter plots every machine as: "
        "X = how fast it runs (Performance), Y = how clean it runs (Quality / FPY). "
        "Bubble size = total scrap units generated. "
        "The ideal quadrant is top-right (Fast & Clean). "
        "Machines in Fast & Dirty are producing scrap under speed pressure — "
        "consider slowing them down or increasing inspection frequency. "
        "The shift and product breakdown on the right isolates whether scrap is "
        "a Night-shift problem, a product-compatibility problem, or both."
    )

    st.markdown("<hr style='border-color:rgba(255,255,255,0.08);margin:20px 0;'>",
                unsafe_allow_html=True)

    # ══════════════════════════════════════════════════════════════════════════
    # MODEL G — QUALITY RISK PREDICTOR
    # ══════════════════════════════════════════════════════════════════════════
    st.markdown(
        f'<div style="font-size:13px;font-weight:600;color:{PURPLE};margin-bottom:10px;">'
        f'Model G — Quality Risk Predictor</div>',
        unsafe_allow_html=True,
    )

    # Build prediction grid: 3 shifts × top products for selected machine
    mrow_q   = mach_enc_q[mach_enc_q["MachineID"] == machine_id]
    top5_prods = (
        orders_q[orders_q["MachineID"] == machine_id]["ProductID"]
        .value_counts().head(5).index.tolist()
    )
    if not top5_prods:
        top5_prods = orders_q["ProductID"].value_counts().head(5).index.tolist()

    prod_names = (orders[["ProductID","ProductName"]].drop_duplicates()
                  .set_index("ProductID")["ProductName"].to_dict())

    SHIFT_NUM = {"Morning": 0, "Evening": 1, "Night": 2}
    grid_q = []
    for shift in SHIFT_Q:
        for prod in top5_prods:
            feat = {
                "dow": 0, "month": 1,
                "is_night": int(shift == "Night"),
                "is_monday": 1,
                "shift_code": SHIFT_NUM[shift],
            }
            for sf in shift_feat_q:
                feat[sf] = int(sf == f"shift_{shift}")
            for c in mach_feat_q:
                feat[c] = float(mrow_q[c].values[0]) if (len(mrow_q) > 0 and c in mrow_q.columns) else 0.0
            for pf in prod_feat_q:
                feat[pf] = 0.0
            pk = f"prod_{prod}"
            if pk in prod_feat_q:
                feat[pk] = 1.0
            pred_dr = float(reg_q.predict(pd.DataFrame([feat])[FEAT_Q].fillna(0))[0])
            grid_q.append({
                "Shift": shift,
                "ProductID": prod,
                "ProductName": prod_names.get(prod, prod)[:20],
                "pred_defect": max(0.0, pred_dr),
            })

    grid_qdf = pd.DataFrame(grid_q)

    col_g1, col_g2 = st.columns([2.2, 1.8])

    with col_g1:
        # Heatmap: Shift × Product, color = predicted defect rate
        pivot_q = grid_qdf.pivot(index="Shift", columns="ProductName", values="pred_defect")
        pivot_q = pivot_q.reindex(SHIFT_Q)

        fig_qheat = go.Figure(go.Heatmap(
            z=pivot_q.values,
            x=list(pivot_q.columns),
            y=list(pivot_q.index),
            colorscale=[
                [0.00, "#1A4D2E"],
                [0.40, "#2ECC71"],
                [0.65, "#F39C12"],
                [1.00, "#C0392B"],
            ],
            zmin=0.0, zmax=0.18,
            text=[[f"{v:.1%}" for v in row] for row in pivot_q.values],
            texttemplate="%{text}",
            textfont=dict(size=12, color="white"),
            hovertemplate="<b>%{y} · %{x}</b><br>Predicted defect rate: %{z:.2%}<extra></extra>",
            showscale=True,
            colorbar=dict(
                tickformat=".0%", thickness=10, len=0.7,
                title=dict(text="Defect", side="right"),
                tickfont=dict(size=9),
            ),
        ))
        fig_qheat.update_layout(
            title=f"Predicted Defect Rate — Shift × Product  ({disp_name})",
            xaxis=dict(title="", tickangle=-30, tickfont=dict(size=10)),
            yaxis=dict(title=""),
            plot_bgcolor=BG, paper_bgcolor=BG, font=dict(color=TEXT),
            height=260, margin=dict(l=10, r=70, t=45, b=60),
        )
        st.plotly_chart(fig_qheat, use_container_width=True)

    with col_g2:
        # Top 3 highest-risk combinations as action cards
        worst_combos = grid_qdf.sort_values("pred_defect", ascending=False).head(3)
        best_combo   = grid_qdf.sort_values("pred_defect").iloc[0]

        st.markdown(
            f'<div style="font-size:11px;font-weight:600;color:{TEXT};opacity:0.65;'
            f'margin-bottom:8px;text-transform:uppercase;letter-spacing:0.6px;">'
            f'Highest Risk Combinations</div>',
            unsafe_allow_html=True,
        )
        for _, wr in worst_combos.iterrows():
            dr   = float(wr["pred_defect"])
            clr  = RED if dr > 0.10 else "#F39C12"
            badge = "CRITICAL" if dr > 0.10 else "HIGH RISK"
            st.markdown(
                f'<div style="background:rgba(0,0,0,0.2);border-left:3px solid {clr};'
                f'border-radius:6px;padding:9px 12px;margin-bottom:7px;">'
                f'<div style="display:flex;justify-content:space-between;align-items:center;">'
                f'<span style="font-size:11px;font-weight:600;color:white;">'
                f'{wr["Shift"]} · {wr["ProductName"]}</span>'
                f'<span style="font-size:10px;font-weight:700;color:{clr};'
                f'background:rgba(0,0,0,0.3);border-radius:3px;padding:1px 5px;">'
                f'{badge}</span>'
                f'</div>'
                f'<div style="font-size:20px;font-weight:700;color:{clr};margin:3px 0;">'
                f'{dr:.1%} defect rate</div>'
                f'<div style="font-size:10px;color:{TEXT};opacity:0.5;">'
                f'→ Assign inspector at shift start</div>'
                f'</div>',
                unsafe_allow_html=True,
            )

        # Best combo — safe to run without extra inspection
        dr_b  = float(best_combo["pred_defect"])
        st.markdown(
            f'<div style="background:rgba(0,0,0,0.15);border-left:3px solid {GREEN};'
            f'border-radius:6px;padding:9px 12px;margin-top:2px;">'
            f'<div style="font-size:10px;color:{GREEN};font-weight:600;'
            f'text-transform:uppercase;letter-spacing:0.5px;">Safest Combination</div>'
            f'<div style="font-size:12px;color:white;margin:3px 0;">'
            f'{best_combo["Shift"]} · {best_combo["ProductName"]}</div>'
            f'<div style="font-size:14px;font-weight:700;color:{GREEN};">'
            f'{dr_b:.1%} predicted defect rate</div>'
            f'</div>',
            unsafe_allow_html=True,
        )

    info_box(
        "Model G answers WHAT TO DO. A Random Forest trained on 3 years of shift data "
        "predicts the expected defect rate for every Shift × Product combination on the selected machine. "
        "Red cells = assign a quality inspector at the start of that shift. "
        "Green cells = standard sampling is sufficient. "
        "Use this heatmap to schedule inspection resources before the week begins — "
        "focus human attention where the model predicts the highest scrap probability."
    )
