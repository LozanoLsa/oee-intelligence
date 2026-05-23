"""
bot/keyboards.py — Inline keyboard builders for every menu step.
"""

from telegram import InlineKeyboardButton, InlineKeyboardMarkup
from api import data_loader as dl

BACK = [InlineKeyboardButton("← Back", callback_data="back")]


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 Overview",      callback_data="cat_overview")],
        [InlineKeyboardButton("🔴 Availability",  callback_data="cat_avail")],
        [InlineKeyboardButton("⚡ Performance",   callback_data="cat_perf")],
        [InlineKeyboardButton("⭐ Quality",       callback_data="cat_qual")],
    ])


def overview_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🏭 Plant Snapshot",      callback_data="q_snapshot")],
        [InlineKeyboardButton("⚠️ Critical Machines",   callback_data="q_critical")],
        BACK,
    ])


def avail_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🎯 Predict Next Failure", callback_data="q_predict")],
        [InlineKeyboardButton("📊 MTBF Fleet",           callback_data="q_mtbf_fleet")],
        [InlineKeyboardButton("🔍 MTBF Single Machine",  callback_data="q_mtbf_machine")],
        BACK,
    ])


def perf_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🗺️ VSM × Year Evolution",    callback_data="q_vsm_year")],
        [InlineKeyboardButton("📉 Area Monthly Deviation",  callback_data="q_area_dev")],
        [InlineKeyboardButton("📦 Weekly Forecast",         callback_data="q_forecast")],
        BACK,
    ])


def qual_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🏆 FPY by VSM",              callback_data="q_fpy")],
        [InlineKeyboardButton("⚖️ Speed vs Quality",        callback_data="q_tradeoff")],
        [InlineKeyboardButton("🧪 Defect Risk Predictor",   callback_data="q_risk")],
        BACK,
    ])


def period_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Last 7 days",   callback_data="period_7d"),
         InlineKeyboardButton("Last 30 days",  callback_data="period_30d")],
        [InlineKeyboardButton("Last 3 months", callback_data="period_90d"),
         InlineKeyboardButton("Last 6 months", callback_data="period_180d")],
        [InlineKeyboardButton("Year to date",  callback_data="period_ytd")],
        [InlineKeyboardButton("2024", callback_data="period_2024"),
         InlineKeyboardButton("2023", callback_data="period_2023"),
         InlineKeyboardButton("2022", callback_data="period_2022")],
        BACK,
    ])


def vsm_menu(include_all: bool = True) -> InlineKeyboardMarkup:
    row = [InlineKeyboardButton("Alpha", callback_data="vsm_Alpha"),
           InlineKeyboardButton("Beta",  callback_data="vsm_Beta"),
           InlineKeyboardButton("Gamma", callback_data="vsm_Gamma")]
    buttons = [row]
    if include_all:
        buttons.append([InlineKeyboardButton("All VSMs", callback_data="vsm_All")])
    buttons.append(BACK)
    return InlineKeyboardMarkup(buttons)


def machine_menu(vsm: str) -> InlineKeyboardMarkup:
    """Show machines for the selected VSM using display names."""
    from bot.display import DISPLAY_NAME
    mids = [m for m, v in dl.VSM_MAP.items() if v == vsm]
    rows = []
    for i in range(0, len(mids), 3):
        chunk = mids[i:i+3]
        rows.append([
            InlineKeyboardButton(DISPLAY_NAME.get(m, m), callback_data=f"mach_{m}")
            for m in chunk
        ])
    rows.append(BACK)
    return InlineKeyboardMarkup(rows)


def shift_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Morning",  callback_data="shift_Morning"),
         InlineKeyboardButton("Evening",  callback_data="shift_Evening"),
         InlineKeyboardButton("Night",    callback_data="shift_Night")],
        BACK,
    ])


def area_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("Machining", callback_data="area_Machining")],
        [InlineKeyboardButton("Painting",  callback_data="area_Painting")],
        [InlineKeyboardButton("Assembly",  callback_data="area_Assembly")],
        BACK,
    ])


def product_menu() -> InlineKeyboardMarkup:
    """Top 10 products + Other."""
    prods = dl.orders["ProductID"].value_counts().head(10).index.tolist()
    prod_names = dl.products.set_index("ProductID")["ProductName"].to_dict() if dl.products is not None else {}
    rows = []
    for i in range(0, len(prods), 2):
        chunk = prods[i:i+2]
        rows.append([
            InlineKeyboardButton(prod_names.get(p, p)[:20], callback_data=f"prod_{p}")
            for p in chunk
        ])
    rows.append([InlineKeyboardButton("Other / Skip", callback_data="prod_Other")])
    rows.append(BACK)
    return InlineKeyboardMarkup(rows)


def dow_menu() -> InlineKeyboardMarkup:
    days = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]
    return InlineKeyboardMarkup([
        [InlineKeyboardButton(d, callback_data=f"dow_{i}") for i, d in enumerate(days[:4])],
        [InlineKeyboardButton(d, callback_data=f"dow_{i+4}") for i, d in enumerate(days[4:])],
        BACK,
    ])
