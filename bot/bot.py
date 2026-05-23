"""
bot/bot.py — OEE Intelligence Telegram Bot
Entry point. Loads models once, then starts polling.

Run:
    python -m bot.bot
"""

import os
import logging
from dotenv import load_dotenv
from telegram import BotCommand
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    ConversationHandler, MessageHandler, filters,
)

from api import data_loader as dl
from bot.nl_handler import handle_nl
from bot.handlers import (
    start, menu, status_cmd, alerts_cmd,
    category_cb, query_cb, period_cb, vsm_cb,
    machine_cb, shift_cb, area_cb, product_cb, dow_cb,
    MAIN_MENU, SUB_MENU, SELECT_PERIOD, SELECT_VSM,
    SELECT_MACHINE, SELECT_SHIFT, SELECT_AREA,
    SELECT_PRODUCT, SELECT_DOW,
)
from bot import formatters as fmt
from bot.queries import daily_kpi_report

load_dotenv()
logging.basicConfig(
    format="%(asctime)s | %(levelname)s | %(message)s",
    level=logging.INFO,
)
log = logging.getLogger(__name__)

TOKEN = os.getenv("TELEGRAM_TOKEN")
CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")   # optional — for proactive alerts


# ── Daily KPI Report (08:00) ──────────────────────────────────────────────────
async def daily_kpi_job(ctx):
    """Runs at 08:00 — sends KPI summary for the last recorded date."""
    if not ctx.bot_data.get("alerts_on", True):
        return
    if not CHAT_ID:
        return
    text = fmt.fmt_daily_kpi(daily_kpi_report())
    await ctx.bot.send_message(chat_id=CHAT_ID, text=text, parse_mode="Markdown")


# ── Main ──────────────────────────────────────────────────────────────────────
def main():
    # 1. Load data and train all models
    log.info("Loading data and training models…")
    dl.load_and_train()
    log.info("Models ready.")

    if not TOKEN:
        raise ValueError("TELEGRAM_TOKEN not set in .env")

    # 2. Build app
    app = Application.builder().token(TOKEN).build()

    # 3. Conversation handler — button-driven menu
    conv = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            CommandHandler("menu",  menu),
        ],
        states={
            MAIN_MENU:      [CallbackQueryHandler(category_cb, pattern="^cat_")],
            SUB_MENU:       [CallbackQueryHandler(query_cb,    pattern="^(q_|back)")],
            SELECT_PERIOD:  [CallbackQueryHandler(period_cb,   pattern="^(period_|back)")],
            SELECT_VSM:     [CallbackQueryHandler(vsm_cb,      pattern="^(vsm_|back)")],
            SELECT_MACHINE: [CallbackQueryHandler(machine_cb,  pattern="^(mach_|back)")],
            SELECT_SHIFT:   [CallbackQueryHandler(shift_cb,    pattern="^(shift_|back)")],
            SELECT_AREA:    [CallbackQueryHandler(area_cb,     pattern="^(area_|back)")],
            SELECT_PRODUCT: [CallbackQueryHandler(product_cb,  pattern="^(prod_|back)")],
            SELECT_DOW:     [CallbackQueryHandler(dow_cb,      pattern="^(dow_|back)")],
        },
        fallbacks=[CommandHandler("menu", menu)],
        per_message=False,
    )

    app.add_handler(conv)
    app.add_handler(CommandHandler("status", status_cmd))
    app.add_handler(CommandHandler("alerts", alerts_cmd))

    # Natural language — catches any free text that isn't a command or button
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_nl))

    # 4. Daily KPI report (08:00)
    if CHAT_ID:
        app.job_queue.run_daily(
            daily_kpi_job,
            time=__import__("datetime").time(8, 0, 0),
            name="daily_kpi_08h",
        )
        log.info("Daily KPI report scheduled at 08:00.")
    else:
        log.warning("TELEGRAM_CHAT_ID not set — daily KPI report disabled.")

    # 5. Set bot commands (shows up in Telegram menu)
    async def post_init(application):
        await application.bot.set_my_commands([
            BotCommand("menu",    "Open main menu"),
            BotCommand("status",  "Quick plant snapshot (last 30 days)"),
            BotCommand("alerts",  "Toggle daily KPI report on/off"),
        ])

    app.post_init = post_init

    log.info("Bot is running. Press Ctrl+C to stop.")
    app.run_polling(drop_pending_updates=True)


if __name__ == "__main__":
    main()
