"""
bot/formatters.py — Convert query result dicts into readable Telegram messages.
"""

from bot.display import DISPLAY_NAME


def _oee_bar(v: float) -> str:
    filled = int(v * 10)
    return "█" * filled + "░" * (10 - filled)


def fmt_plant_snapshot(d: dict) -> str:
    lines = [
        f"🏭 *Plant Snapshot — {d['period']}*",
        f"",
        f"Fleet OEE: *{d['fleet_oee']:.1%}* {d['fleet_delta']}",
        f"🟢 Good (≥80%): {d['green']} machines",
        f"🟡 Monitor (70-80%): {d['amber']} machines",
        f"🔴 Critical (<70%): {d['red']} machines",
        f"",
        f"*OEE by VSM:*",
    ]
    for r in d["vsm"]:
        bar = _oee_bar(r["oee"])
        lines.append(f"  {r['vsm']:<6} {r['oee']:.1%} {bar} {r['delta']}")
    return "\n".join(lines)


def fmt_critical_machines(d: dict) -> str:
    lines = [f"⚠️ *Critical Machines — {d['period']}*", ""]
    for i, r in enumerate(d["machines"], 1):
        emoji = "🔴" if r["oee"] < 0.70 else "🟡"
        lines.append(
            f"{i}. {emoji} *{r['machine_name']}* ({r['vsm']})\n"
            f"   OEE: {r['oee']:.1%} {r['delta']}"
        )
    return "\n".join(lines)


def fmt_mtbf_fleet(d: dict) -> str:
    lines = [f"📊 *MTBF Fleet — {d['vsm']} — {d['period']}*", ""]
    if not d["machines"]:
        return lines[0] + "\nNo data for this period."
    for r in d["machines"]:
        lines.append(
            f"{r['risk_level']} *{r['machine_name']}*\n"
            f"   MTBF: {r['mtbf']:.1f} shifts  |  MTTR: {r['mttr']:.0f} min  "
            f"  (ESS: {r['eff_sample']})"
        )
    return "\n".join(lines)


def fmt_mtbf_machine(d: dict) -> str:
    if "error" in d:
        return f"⚠️ {d['error']}"
    return (
        f"🔍 *MTBF — {d['machine_name']} ({d['vsm']}) — {d['period']}*\n\n"
        f"MTBF:          *{d['mtbf_shifts']:.1f} shifts*\n"
        f"MTTR:          *{d['mttr_min']:.0f} min*\n"
        f"Theoretical A: *{d['avail_th']:.1%}*\n"
        f"Since last:    *{d['since_last']:.1f} shifts*\n"
        f"Risk:          {d['risk_level']}\n"
        f"Failures (n):  {d['n_failures']}  |  ESS: {d['eff_sample']}\n"
        f"Last failure:  {d['last_failure']}"
    )


def fmt_area_deviation(d: dict) -> str:
    lines = [
        f"📉 *{d['area']} Monthly Deviation — {d['period']}*",
        f"Area mean: {d['area_mean']:.1%}", ""
    ]
    for r in d["months"]:
        arrow = "↑" if r["deviation"] >= 0 else "↓"
        sign  = "+" if r["deviation"] >= 0 else ""
        lines.append(
            f"  {r['label']}  {r['performance']:.1%}  "
            f"{arrow} {sign}{r['deviation']*100:.1f}pp"
        )
    return "\n".join(lines)


def fmt_fpy(d: dict) -> str:
    lines = [f"⭐ *FPY by VSM — {d['period']}*", f"Fleet FPY: *{d['fleet_fpy']:.2%}*", ""]
    for r in d["vsm"]:
        bar = _oee_bar(r["fpy"])
        lines.append(f"  {r['vsm']:<6} {r['fpy']:.2%} {bar} {r['delta']}")
    lines += ["", "*Worst machines:*"]
    for r in d["worst_machines"]:
        lines.append(f"  🔴 {r['machine_name']} ({r['vsm']})  FPY: {r['fpy']:.2%}")
    return "\n".join(lines)


def fmt_tradeoff(d: dict) -> str:
    lines = [
        f"⚖️ *Speed vs Quality — {d['vsm']} — {d['period']}*",
        f"Median Performance: {d['perf_median']:.1%}  |  "
        f"Median Quality: {d['qual_median']:.2%}", ""
    ]
    for quad, machines in d["quadrants"].items():
        if machines:
            names = ", ".join(machines)
            lines.append(f"*{quad}*\n  {names}")
    return "\n".join(lines)


def fmt_predict_failure(d: dict) -> str:
    if "error" in d:
        return f"⚠️ {d['error']}"
    top = d["top_3"]
    lines = [
        f"🎯 *Failure Prediction — {d['machine_name']} ({d['vsm']})*", ""
    ]
    for i, t in enumerate(top):
        bar   = "🥇" if i == 0 else "🥈" if i == 1 else "🥉"
        lines.append(f"{bar} {t['type']}: *{t['prob']:.1%}*")
    lines += ["", "💡 Inspect the highest-probability component before next shift."]
    return "\n".join(lines)


def fmt_defect_risk(d: dict) -> str:
    if "error" in d:
        return f"⚠️ {d['error']}"
    return (
        f"🧪 *Defect Risk — {d['machine_name']} ({d['vsm']})*\n\n"
        f"Shift:    {d['shift']}\n"
        f"Product:  {d['product_id']}\n\n"
        f"Predicted defect rate: *{d['defect_rate']:.2%}*\n"
        f"Risk level: {d['risk_level']}\n\n"
        f"💡 {d['recommendation']}"
    )


def fmt_forecast(d: dict) -> str:
    if "error" in d:
        return f"⚠️ {d['error']}"
    lines = [
        f"📦 *Weekly Forecast — {d['machine_name']} ({d['vsm']}) — {d['shift']}*", ""
    ]
    cur_week = 0
    for r in d["weeks"]:
        if r["week"] != cur_week:
            cur_week = r["week"]
            lines.append(f"*Week {cur_week}*")
        gap_sign = "+" if r["gap"] >= 0 else ""
        lines.append(
            f"  {r['day'][:3]}  Plan:{r['planned']:.0f}  "
            f"Exp:{r['expected']:.0f}  Gap:{gap_sign}{r['gap']:.0f}  "
            f"({r['compliance']:.0f}%)"
        )
    return "\n".join(lines)


def fmt_daily_kpi(d: dict) -> str:
    lines = [
        f"📋 *Daily KPI Report — {d['date']}*", "",
        f"Fleet OEE: *{d['fleet_oee']:.1%}*", "",
        f"`{'':8} {'OEE':>6}  {'Avail':>6}  {'Perf':>6}  {'Quality':>7}`",
    ]
    for r in d["vsm"]:
        lines.append(
            f"`{r['vsm']:<8} {r['oee']:>5.1%}  {r['avail']:>5.1%}  "
            f"{r['perf']:>5.1%}  {r['qual']:>6.2%}`"
        )
    lines += [
        "",
        f"🟢 Best:  *{d['best']['name']}* ({d['best']['vsm']}) — {d['best']['oee']:.1%}",
        f"🔴 Worst: *{d['worst']['name']}* ({d['worst']['vsm']}) — {d['worst']['oee']:.1%}",
    ]
    return "\n".join(lines)
