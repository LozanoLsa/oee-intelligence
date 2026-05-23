"""
bot/handlers.py — Conversation state handlers for every menu step.
"""

from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

from bot import keyboards as kb
from bot import formatters as fmt
from bot import queries as qr

# ── Conversation states ───────────────────────────────────────────────────────
(MAIN_MENU, SUB_MENU, SELECT_PERIOD, SELECT_VSM,
 SELECT_MACHINE, SELECT_SHIFT, SELECT_AREA,
 SELECT_PRODUCT, SELECT_DOW) = range(9)

WELCOME = (
    "👋 Welcome to *OEE Intelligence Bot*\n\n"
    "Real-time manufacturing analytics at your fingertips.\n"
    "Choose a category to get started:"
)


# ── /start and /menu ──────────────────────────────────────────────────────────
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    ctx.user_data.clear()
    await update.message.reply_text(WELCOME, parse_mode="Markdown",
                                    reply_markup=kb.main_menu())
    return MAIN_MENU


async def menu(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    ctx.user_data.clear()
    await update.message.reply_text("Main menu:", parse_mode="Markdown",
                                    reply_markup=kb.main_menu())
    return MAIN_MENU


# ── Category selection ────────────────────────────────────────────────────────
async def category_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "cat_overview":
        ctx.user_data["cat"] = "overview"
        await q.edit_message_text("📊 *Overview*\nSelect analysis:",
                                  parse_mode="Markdown", reply_markup=kb.overview_menu())
    elif data == "cat_avail":
        ctx.user_data["cat"] = "avail"
        await q.edit_message_text("🔴 *Availability*\nSelect analysis:",
                                  parse_mode="Markdown", reply_markup=kb.avail_menu())
    elif data == "cat_perf":
        ctx.user_data["cat"] = "perf"
        await q.edit_message_text("⚡ *Performance*\nSelect analysis:",
                                  parse_mode="Markdown", reply_markup=kb.perf_menu())
    elif data == "cat_qual":
        ctx.user_data["cat"] = "qual"
        await q.edit_message_text("⭐ *Quality*\nSelect analysis:",
                                  parse_mode="Markdown", reply_markup=kb.qual_menu())
    return SUB_MENU


# ── Query selection ───────────────────────────────────────────────────────────
# Queries that need a period selector first
PERIOD_QUERIES = {"q_snapshot","q_critical","q_mtbf_fleet","q_mtbf_machine",
                  "q_area_dev","q_fpy","q_tradeoff","q_vsm_year"}
# Queries that need VSM selection
VSM_QUERIES    = {"q_mtbf_fleet","q_mtbf_machine","q_predict","q_fpy",
                  "q_tradeoff","q_forecast","q_risk"}
# Queries that need machine selection
MACH_QUERIES   = {"q_mtbf_machine","q_predict","q_forecast","q_risk"}

async def query_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "back":
        return await _go_back(q, ctx)

    ctx.user_data["query"] = data

    # VSM Year — no period, no VSM filter → show directly
    if data == "q_vsm_year":
        from api import data_loader as dl
        df = dl.perf_df.groupby(["VSM","Year"])["Performance"].mean().reset_index()
        lines = ["🗺️ *VSM × Year Performance*\n"]
        for year in sorted(df["Year"].unique()):
            lines.append(f"*{int(year)}*")
            for vsm in ["Alpha","Beta","Gamma"]:
                val = df[(df["VSM"]==vsm)&(df["Year"]==year)]["Performance"]
                if len(val):
                    lines.append(f"  {vsm}: {float(val.iloc[0]):.1%}")
        await q.edit_message_text("\n".join(lines), parse_mode="Markdown",
                                  reply_markup=kb.main_menu())
        return MAIN_MENU

    # Area deviation — needs area, then period
    if data == "q_area_dev":
        await q.edit_message_text("📉 Select area:", parse_mode="Markdown",
                                  reply_markup=kb.area_menu())
        return SELECT_AREA

    # Predict failure — needs VSM then machine (no period)
    if data == "q_predict":
        await q.edit_message_text("🎯 Select VSM:", parse_mode="Markdown",
                                  reply_markup=kb.vsm_menu(include_all=False))
        return SELECT_VSM

    # Defect risk — needs VSM, machine, shift, product, dow
    if data == "q_risk":
        await q.edit_message_text("🧪 Select VSM:", parse_mode="Markdown",
                                  reply_markup=kb.vsm_menu(include_all=False))
        return SELECT_VSM

    # Forecast — needs VSM, machine, shift
    if data == "q_forecast":
        await q.edit_message_text("📦 Select VSM:", parse_mode="Markdown",
                                  reply_markup=kb.vsm_menu(include_all=False))
        return SELECT_VSM

    # All other queries → period first
    if data in PERIOD_QUERIES:
        await q.edit_message_text("📅 Select time period:", parse_mode="Markdown",
                                  reply_markup=kb.period_menu())
        return SELECT_PERIOD

    return SUB_MENU


# ── Period selection ──────────────────────────────────────────────────────────
async def period_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "back":
        return await _go_back(q, ctx)

    period = data.replace("period_", "")
    ctx.user_data["period"] = period
    query  = ctx.user_data.get("query","")

    # Queries that also need VSM
    if query in {"q_mtbf_fleet","q_fpy","q_tradeoff"}:
        await q.edit_message_text("Select VSM:", parse_mode="Markdown",
                                  reply_markup=kb.vsm_menu(include_all=True))
        return SELECT_VSM

    # Queries that need machine (via VSM first)
    if query == "q_mtbf_machine":
        await q.edit_message_text("Select VSM:", parse_mode="Markdown",
                                  reply_markup=kb.vsm_menu(include_all=False))
        return SELECT_VSM

    # Direct result queries
    return await _compute_result(q, ctx)


# ── VSM selection ─────────────────────────────────────────────────────────────
async def vsm_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "back":
        return await _go_back(q, ctx)

    vsm = data.replace("vsm_","")
    if vsm == "All": vsm = None
    ctx.user_data["vsm"] = vsm
    query = ctx.user_data.get("query","")

    # Needs machine selection next
    if query in {"q_mtbf_machine","q_predict","q_forecast","q_risk"}:
        target_vsm = vsm or "Alpha"
        await q.edit_message_text(f"Select machine ({target_vsm}):",
                                  parse_mode="Markdown",
                                  reply_markup=kb.machine_menu(target_vsm))
        return SELECT_MACHINE

    # Fleet-level queries with VSM filter → show result
    return await _compute_result(q, ctx)


# ── Machine selection ─────────────────────────────────────────────────────────
async def machine_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "back":
        return await _go_back(q, ctx)

    machine_id = data.replace("mach_","")
    ctx.user_data["machine_id"] = machine_id
    query = ctx.user_data.get("query","")

    # Needs shift next
    if query in {"q_forecast","q_risk"}:
        await q.edit_message_text("Select shift:", parse_mode="Markdown",
                                  reply_markup=kb.shift_menu())
        return SELECT_SHIFT

    # Predict failure / MTBF machine → result
    return await _compute_result(q, ctx)


# ── Shift selection ───────────────────────────────────────────────────────────
async def shift_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "back":
        return await _go_back(q, ctx)

    shift = data.replace("shift_","")
    ctx.user_data["shift"] = shift
    query = ctx.user_data.get("query","")

    if query == "q_risk":
        await q.edit_message_text("Select product:", parse_mode="Markdown",
                                  reply_markup=kb.product_menu())
        return SELECT_PRODUCT

    return await _compute_result(q, ctx)


# ── Area selection ────────────────────────────────────────────────────────────
async def area_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "back":
        return await _go_back(q, ctx)

    ctx.user_data["area"] = data.replace("area_","")
    await q.edit_message_text("📅 Select time period:", parse_mode="Markdown",
                              reply_markup=kb.period_menu())
    return SELECT_PERIOD


# ── Product selection ─────────────────────────────────────────────────────────
async def product_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "back":
        return await _go_back(q, ctx)

    ctx.user_data["product_id"] = data.replace("prod_","")
    await q.edit_message_text("Select day of week:", parse_mode="Markdown",
                              reply_markup=kb.dow_menu())
    return SELECT_DOW


# ── Day of week selection ─────────────────────────────────────────────────────
async def dow_cb(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    q = update.callback_query
    await q.answer()
    data = q.data

    if data == "back":
        return await _go_back(q, ctx)

    ctx.user_data["dow"] = int(data.replace("dow_",""))
    return await _compute_result(q, ctx)


# ── Result computation ────────────────────────────────────────────────────────
async def _compute_result(q, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    ud    = ctx.user_data
    query = ud.get("query","")
    await q.edit_message_text("⏳ Computing...", parse_mode="Markdown")

    try:
        if query == "q_snapshot":
            data = qr.plant_snapshot(ud["period"])
            text = fmt.fmt_plant_snapshot(data)

        elif query == "q_critical":
            data = qr.critical_machines(ud["period"])
            text = fmt.fmt_critical_machines(data)

        elif query == "q_mtbf_fleet":
            data = qr.mtbf_fleet(ud["period"], ud.get("vsm"))
            text = fmt.fmt_mtbf_fleet(data)

        elif query == "q_mtbf_machine":
            data = qr.mtbf_machine(ud["machine_id"], ud["period"])
            text = fmt.fmt_mtbf_machine(data)

        elif query == "q_area_dev":
            data = qr.area_deviation(ud["area"], ud["period"])
            text = fmt.fmt_area_deviation(data)

        elif query == "q_fpy":
            data = qr.fpy_vsm(ud["period"], ud.get("vsm"))
            text = fmt.fmt_fpy(data)

        elif query == "q_tradeoff":
            data = qr.tradeoff(ud["period"], ud.get("vsm"))
            text = fmt.fmt_tradeoff(data)

        elif query == "q_predict":
            data = qr.predict_failure(ud["machine_id"])
            text = fmt.fmt_predict_failure(data)

        elif query == "q_forecast":
            data = qr.weekly_forecast(ud["machine_id"], ud.get("shift","Morning"),
                                      ud.get("product_id"))
            text = fmt.fmt_forecast(data)

        elif query == "q_risk":
            data = qr.defect_risk(ud["machine_id"], ud.get("shift","Morning"),
                                  ud.get("product_id","Other"), ud.get("dow", 0))
            text = fmt.fmt_defect_risk(data)

        else:
            text = "⚠️ Unknown query."

    except Exception as e:
        text = f"⚠️ Error: {e}"

    await q.edit_message_text(text, parse_mode="Markdown",
                              reply_markup=kb.main_menu())
    ctx.user_data.clear()
    return MAIN_MENU


# ── Back navigation ───────────────────────────────────────────────────────────
async def _go_back(q, ctx: ContextTypes.DEFAULT_TYPE) -> int:
    cat = ctx.user_data.get("cat","")
    menu_map = {
        "overview": ("📊 *Overview*\nSelect analysis:", kb.overview_menu(), SUB_MENU),
        "avail":    ("🔴 *Availability*\nSelect analysis:", kb.avail_menu(), SUB_MENU),
        "perf":     ("⚡ *Performance*\nSelect analysis:", kb.perf_menu(), SUB_MENU),
        "qual":     ("⭐ *Quality*\nSelect analysis:", kb.qual_menu(), SUB_MENU),
    }
    if cat in menu_map:
        txt, mkp, state = menu_map[cat]
        await q.edit_message_text(txt, parse_mode="Markdown", reply_markup=mkp)
        return state

    await q.edit_message_text("Main menu:", parse_mode="Markdown",
                              reply_markup=kb.main_menu())
    return MAIN_MENU


# ── /status shortcut ──────────────────────────────────────────────────────────
async def status_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Quick: /status → plant snapshot last 30 days."""
    data = qr.plant_snapshot("30d")
    text = fmt.fmt_plant_snapshot(data)
    await update.message.reply_text(text, parse_mode="Markdown",
                                    reply_markup=kb.main_menu())


# ── /alerts ───────────────────────────────────────────────────────────────────
async def alerts_cmd(update: Update, ctx: ContextTypes.DEFAULT_TYPE) -> None:
    """Toggle automatic shift alerts on/off."""
    current = ctx.bot_data.get("alerts_on", True)
    ctx.bot_data["alerts_on"] = not current
    state = "ON ✅" if not current else "OFF ❌"
    await update.message.reply_text(
        f"Shift alerts are now *{state}*", parse_mode="Markdown")
