"""
bot/nl_handler.py — Natural language query handler using Ollama.

Receives free-text Telegram messages, uses Llama 3.2 with tool calling
to identify the right query, executes it against real data, and replies
with the formatted result + a natural language summary.
"""

import logging
import ollama
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

from bot import queries as q
from bot import formatters as fmt
from bot import keyboards as kb

log = logging.getLogger(__name__)
MODEL = "llama3.2"

# ── Tool definitions ──────────────────────────────────────────────────────────
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "plant_snapshot",
            "description": (
                "Fleet OEE overview: overall OEE, machine status counts "
                "(good/monitor/critical), and OEE breakdown by VSM."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "enum": ["7d","30d","90d","180d","ytd","2024","2023","2022"],
                        "description": (
                            "7d=last 7 days, 30d=last 30 days, 90d=last 3 months, "
                            "180d=last 6 months, ytd=year to date, or a specific year. "
                            "Default: 30d."
                        ),
                    }
                },
                "required": ["period"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "critical_machines",
            "description": "The 5 machines with the lowest OEE in the selected period.",
            "parameters": {
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "enum": ["7d","30d","90d","180d","ytd","2024","2023","2022"],
                    }
                },
                "required": ["period"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "fpy_vsm",
            "description": (
                "First Pass Yield (quality / scrap rate) by VSM "
                "and the 3 worst machines fleet-wide."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "enum": ["7d","30d","90d","180d","ytd","2024","2023","2022"],
                    },
                    "vsm": {
                        "type": "string",
                        "enum": ["Alpha","Beta","Gamma"],
                        "description": "Optional: filter by VSM.",
                    },
                },
                "required": ["period"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "tradeoff",
            "description": (
                "Classify machines into 4 quadrants: Fast&Clean, Fast&Dirty, "
                "Slow&Clean, Slow&Dirty — based on Performance vs Quality."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "enum": ["7d","30d","90d","180d","ytd","2024","2023","2022"],
                    },
                    "vsm": {
                        "type": "string",
                        "enum": ["Alpha","Beta","Gamma"],
                        "description": "Optional: filter by VSM.",
                    },
                },
                "required": ["period"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "mtbf_fleet",
            "description": (
                "Mean Time Between Failures and MTTR for all machines, "
                "ranked by risk level (HIGH / MEDIUM / LOW)."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "period": {
                        "type": "string",
                        "enum": ["7d","30d","90d","180d","ytd","2024","2023","2022"],
                    },
                    "vsm": {
                        "type": "string",
                        "enum": ["Alpha","Beta","Gamma"],
                        "description": "Optional: filter by VSM.",
                    },
                },
                "required": ["period"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "daily_kpi_report",
            "description": (
                "KPI summary for the last recorded date: fleet OEE, "
                "Availability, Performance, Quality by VSM, best and worst machine."
            ),
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

SYSTEM_PROMPT = """You are an OEE manufacturing analytics assistant for a plant with 35 machines
across 3 VSMs: Alpha, Beta, and Gamma.

When the user asks about production metrics, reliability, quality, or machine performance,
call the appropriate function to retrieve real data. Always respond in the same language
the user used. If no period is mentioned, default to 30d.

Only answer questions you have a tool for. If the question is out of scope, politely say so."""


# ── Query dispatcher ──────────────────────────────────────────────────────────
def _run_query(name: str, args: dict) -> tuple[dict, str]:
    """Execute query and return (data_dict, formatted_string)."""
    if name == "plant_snapshot":
        d = q.plant_snapshot(args.get("period", "30d"))
        return d, fmt.fmt_plant_snapshot(d)
    if name == "critical_machines":
        d = q.critical_machines(args.get("period", "30d"))
        return d, fmt.fmt_critical_machines(d)
    if name == "fpy_vsm":
        d = q.fpy_vsm(args.get("period", "30d"), args.get("vsm"))
        return d, fmt.fmt_fpy(d)
    if name == "tradeoff":
        d = q.tradeoff(args.get("period", "30d"), args.get("vsm"))
        return d, fmt.fmt_tradeoff(d)
    if name == "mtbf_fleet":
        d = q.mtbf_fleet(args.get("period", "30d"), args.get("vsm"))
        return d, fmt.fmt_mtbf_fleet(d)
    if name == "daily_kpi_report":
        d = q.daily_kpi_report()
        return d, fmt.fmt_daily_kpi(d)
    return {}, f"Unknown function: {name}"


# ── Main handler ──────────────────────────────────────────────────────────────
async def handle_nl(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    """Process a free-text message through Ollama and reply with real data."""
    user_text = update.message.text.strip()

    await ctx.bot.send_chat_action(
        chat_id=update.effective_chat.id,
        action="typing",
    )

    try:
        # Step 1: Ollama identifies which tool to call
        response = ollama.chat(
            model=MODEL,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user",   "content": user_text},
            ],
            tools=TOOLS,
        )

        msg = response.message

        if msg.tool_calls:
            tool_call = msg.tool_calls[0]
            fn_name = tool_call.function.name
            fn_args = tool_call.function.arguments or {}
            log.info("NL → %s(%s)", fn_name, fn_args)

            # Step 2: Run the real query
            _, formatted = _run_query(fn_name, fn_args)

            # Step 3: Ask Ollama for a one-line natural language intro
            followup = ollama.chat(
                model=MODEL,
                messages=[
                    {"role": "system",    "content": SYSTEM_PROMPT},
                    {"role": "user",      "content": user_text},
                    {"role": "assistant", "content": "",
                     "tool_calls": [tool_call]},
                    {"role": "tool",      "content": formatted},
                    {"role": "user",      "content":
                        "Write one short sentence summarizing the key insight from this data. "
                        "Same language as the user's question."},
                ],
            )
            intro = followup.message.content.strip()
            reply = f"_{intro}_\n\n{formatted}"

        else:
            # Ollama answered directly (out-of-scope or clarification)
            reply = msg.content

        await update.message.reply_text(reply, parse_mode="Markdown")
        await update.message.reply_text(
            "¿Algo más?", reply_markup=kb.main_menu()
        )

    except Exception as exc:
        log.error("NL handler error: %s", exc)
        await update.message.reply_text(
            "No pude procesar tu pregunta. "
            "Intenta reformularla o usa los botones del menú — /menu"
        )

    return 0   # MAIN_MENU = 0 — keeps conversation alive after NL reply
