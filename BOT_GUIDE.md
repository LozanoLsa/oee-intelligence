# OEE Intelligence Bot — User Guide

**Telegram bot for real-time manufacturing analytics.**  
All 7 ML models from the OEE Dashboard, accessible from your phone — no dashboard needed.

Two interaction modes: **button menus** for precise structured queries, and **natural language** for conversational questions in any language.

---

## Getting Started

### 1. Find the bot
Search for your bot username in Telegram (the one you created in BotFather).

### 2. Start the session
Type `/start` — the main menu appears with 4 category buttons.

### 3a. Navigate with buttons
Tap a category and follow the button tree. Use **← Back** at any step to return to the previous menu.

### 3b. Or just ask
Skip the menus entirely — type your question in plain text:

```
"¿Cómo estuvo el OEE el mes pasado?"
"Which machines have the worst quality in 2024?"
"Show me the speed vs quality tradeoff for Beta"
```

The bot understands Spanish and English. If you don't specify a period, it defaults to the last 30 days.

---

## Commands

| Command | What it does |
|---|---|
| `/start` | Opens the main menu |
| `/menu` | Returns to the main menu from anywhere |
| `/status` | Quick plant snapshot — last 30 days (no menu navigation needed) |
| `/alerts` | Toggles the daily KPI report ON / OFF |

---

## Main Menu — 4 Categories

```
📊 Overview       →  Plant-wide KPI summary
🔴 Availability   →  Failure prediction and MTBF reliability
⚡ Performance    →  Production trends and weekly forecast
⭐ Quality        →  Scrap, FPY, and defect risk
```

---

## 📊 Overview

### 🏭 Plant Snapshot
**What it shows:** Fleet OEE, machine count by status (Green / Amber / Red), and OEE breakdown by VSM (Alpha, Beta, Gamma) with trend vs. previous period.

**How to activate:**
```
Main Menu → 📊 Overview → 🏭 Plant Snapshot → [Select period]
```

**Period options:** Last 7 days · Last 30 days · Last 3 months · Last 6 months · Year to date · 2024 · 2023 · 2022

**Sample output:**
```
🏭 Plant Snapshot — Last 30 days

Fleet OEE: 78.4% ↑ 1.2pp
🟢 Good (≥80%): 18 machines
🟡 Monitor (70-80%): 12 machines
🔴 Critical (<70%): 5 machines

OEE by VSM:
  Alpha  82.1% ██████████ ↑ 0.8pp
  Beta   76.3% ████████░░ ↓ 0.5pp
  Gamma  79.1% ████████░░ ↑ 1.1pp
```

---

### ⚠️ Critical Machines
**What it shows:** The 5 machines with the lowest OEE in the selected period, ranked worst to best, with trend vs. the previous period.

**How to activate:**
```
Main Menu → 📊 Overview → ⚠️ Critical Machines → [Select period]
```

**Sample output:**
```
⚠️ Critical Machines — Last 30 days

1. 🔴 LT-B1 (Beta)   OEE: 61.3% ↓ 3.1pp
2. 🔴 PB-B1 (Beta)   OEE: 63.8% ↓ 1.4pp
3. 🟡 CNC-B1 (Beta)  OEE: 70.2% ↑ 0.5pp
...
```

---

## 🔴 Availability

### 🎯 Predict Next Failure
**What it shows:** The most likely failure type for a selected machine, based on its recent history (failures in last 30 days, days since last PM, OEE trend). Powered by **Model A** (RandomForest Classifier).

**How to activate:**
```
Main Menu → 🔴 Availability → 🎯 Predict Next Failure
→ [Select VSM] → [Select machine]
```

> No period selection needed — the model uses the machine's full history.

**Sample output:**
```
🎯 Failure Prediction — CNC-B1 (Beta)

🥇 Spindle Fault:    10.4%
🥈 Sensor Failure:   10.1%
🥉 Conveyor Jam:      9.0%

💡 Inspect the highest-probability component before next shift.
```

---

### 📊 MTBF Fleet
**What it shows:** Mean Time Between Failures and Mean Time To Repair for all machines active in the selected period. Ranked by risk level (HIGH / MEDIUM / LOW). Powered by **Model B** (recency-weighted MTBF, half-life = 180 days).

**How to activate:**
```
Main Menu → 🔴 Availability → 📊 MTBF Fleet
→ [Select period] → [Select VSM or All VSMs]
```

**Sample output:**
```
📊 MTBF Fleet — Beta — Last 30 days

🔴 HIGH  PB-B1     MTBF: 13.7 shifts  MTTR: 103 min  (ESS: 103)
🟡 MED   CNC-B2    MTBF: 28.1 shifts  MTTR:  88 min  (ESS: 78)
🟢 LOW   CNC-B3    MTBF: 41.2 shifts  MTTR:  72 min  (ESS: 136)
```

> **ESS** (Effective Sample Size): how many recent failure events actually drive the estimate. Low ESS = low confidence.

---

### 🔍 MTBF Single Machine
**What it shows:** Full MTBF detail for one machine — MTBF, MTTR, theoretical availability, shifts since last failure, risk level, and sample confidence.

**How to activate:**
```
Main Menu → 🔴 Availability → 🔍 MTBF Single Machine
→ [Select period] → [Select VSM] → [Select machine]
```

**Sample output:**
```
🔍 MTBF — CNC-B1 (Beta) — Last 3 months

MTBF:           13.7 shifts
MTTR:           103 min
Theoretical A:  95.6%
Since last:     3.1 shifts
Risk:           🔴 HIGH
Failures (n):   24  |  ESS: 103
Last failure:   2024-12-28
```

---

## ⚡ Performance

### 🗺️ VSM × Year Evolution
**What it shows:** Average Performance rate grouped by VSM and year (2022 / 2023 / 2024). Useful for spotting multi-year trends per production line. Powered by **Model C**.

**How to activate:**
```
Main Menu → ⚡ Performance → 🗺️ VSM × Year Evolution
```

> No period or VSM selection needed — shows all 3 years and all 3 VSMs at once.

**Sample output:**
```
🗺️ VSM × Year Performance

2022
  Alpha: 82.4%  Beta: 79.1%  Gamma: 80.3%
2023
  Alpha: 81.9%  Beta: 78.6%  Gamma: 81.1%
2024
  Alpha: 83.2%  Beta: 80.4%  Gamma: 82.0%
```

---

### 📉 Area Monthly Deviation
**What it shows:** Monthly Performance per area (Machining / Painting / Assembly), expressed as deviation from that area's own 3-year mean. A positive number means that month was above its historical average; negative means below. Removes shared seasonal effects — reveals area-specific dynamics. Powered by **Model C**.

**How to activate:**
```
Main Menu → ⚡ Performance → 📉 Area Monthly Deviation
→ [Select area] → [Select period]
```

**Sample output:**
```
📉 Machining Monthly Deviation — Last 6 months
Area mean: 82.1%

  2024-07  81.3%  ↓ -0.8pp
  2024-08  80.9%  ↓ -1.2pp   ← summer dip
  2024-09  82.8%  ↑ +0.7pp
  2024-10  83.4%  ↑ +1.3pp
  2024-11  82.6%  ↑ +0.5pp
  2024-12  81.7%  ↓ -0.4pp
```

---

### 📦 Weekly Forecast
**What it shows:** Predicted units produced per day for the next 1–2 weeks, for a selected machine + shift combination. Compares expected output vs. planned quota and shows compliance %. Powered by **Model D** (RandomForest Regressor).

**How to activate:**
```
Main Menu → ⚡ Performance → 📦 Weekly Forecast
→ [Select VSM] → [Select machine] → [Select shift]
```

> No period selection needed — this is a forward-looking forecast.

**Sample output:**
```
📦 Weekly Forecast — CNC-A1 (Alpha) — Morning

Week 1
  Mon  Plan:137  Exp:122  Gap:-15  (89%)
  Tue  Plan:137  Exp:131  Gap: -6  (96%)
  Wed  Plan:137  Exp:135  Gap: -2  (98%)
  Thu  Plan:137  Exp:128  Gap: -9  (93%)
  Fri  Plan:137  Exp:119  Gap:-18  (87%)
```

---

## ⭐ Quality

### 🏆 FPY by VSM
**What it shows:** First Pass Yield (good parts / total parts) by VSM and the 3 worst machines in the fleet for the selected period. Powered by **Model E**.

**How to activate:**
```
Main Menu → ⭐ Quality → 🏆 FPY by VSM
→ [Select period] → [Select VSM or All VSMs]
```

**Sample output:**
```
⭐ FPY by VSM — Last 30 days
Fleet FPY: 96.90%

  Alpha  97.1% ██████████ ↑ 0.3pp
  Beta   96.4% █████████░ ↓ 0.5pp
  Gamma  97.3% ██████████ ↑ 0.1pp

Worst machines:
  🔴 LT-B1  (Beta)   FPY: 94.8%
  🔴 PB-B1  (Beta)   FPY: 95.2%
  🔴 CF-A1  (Alpha)  FPY: 95.6%
```

---

### ⚖️ Speed vs Quality Tradeoff
**What it shows:** Classifies every machine into one of 4 quadrants based on its Performance vs. Quality position relative to the fleet median. Powered by **Model F**.

| Quadrant | Meaning |
|---|---|
| ✅ Fast & Clean | Above median on both — best machines |
| ⚠️ Fast & Dirty | High output but high scrap — speed-quality tradeoff |
| 🔵 Slow & Clean | Conservative but good quality |
| 🔴 Slow & Dirty | Below median on both — priority for action |

**How to activate:**
```
Main Menu → ⭐ Quality → ⚖️ Speed vs Quality
→ [Select period] → [Select VSM or All VSMs]
```

**Sample output:**
```
⚖️ Speed vs Quality — Alpha — Last 30 days
Median Performance: 81.4%  |  Median Quality: 96.9%

✅ Fast & Clean:   CNC-A1, CNC-A3, AS-A2, AS-A4
⚠️ Fast & Dirty:  CNC-A2, PB-A1
🔵 Slow & Clean:  AS-A6, AS-A7, AS-A8
🔴 Slow & Dirty:  CF-A1, AS-A5
```

---

### 🧪 Defect Risk Predictor
**What it shows:** Predicts the defect rate for a specific machine + shift + product + day-of-week combination before production starts. Returns risk level and a concrete recommendation. Powered by **Model G** (RandomForest Regressor).

**How to activate:**
```
Main Menu → ⭐ Quality → 🧪 Defect Risk Predictor
→ [Select VSM] → [Select machine] → [Select shift]
→ [Select product] → [Select day of week]
```

> No period selection needed — this is a forward-looking prediction.

**Sample output:**
```
🧪 Defect Risk — AS-B1 (Beta)

Shift:    Night
Product:  PROD_005

Predicted defect rate: 6.82%
Risk level: 🔴 HIGH

💡 Run first-article inspection every 30 min and verify tool condition.
```

---

## 📋 Daily KPI Report

If `TELEGRAM_CHAT_ID` is set in `.env`, the bot sends an automatic KPI summary every morning at **08:00**.

The report covers the **last recorded date** in the dataset and shows OEE, Availability, Performance, and Quality broken down by VSM, plus the best and worst machine of that day.

**Sample report:**
```
📋 Daily KPI Report — 2024-12-31

Fleet OEE: 78.4%

              OEE    Avail    Perf   Quality
Alpha        82.1%   94.3%   88.2%   98.80%
Beta         74.6%   91.1%   83.4%   97.20%
Gamma        79.3%   93.0%   86.1%   98.90%

🟢 Best:  CNC-A3 (Alpha) — 89.7%
🔴 Worst: LT-B1 (Beta)   — 61.3%
```

Toggle the daily report on/off with `/alerts`.

---

## 🤖 Natural Language Queries (Phase 9)

Skip the button menus and type your question directly. The bot uses **Ollama (llama3.2)** running locally on your machine — no internet connection required, no API costs, data never leaves your network.

### What you can ask

| Example question | What fires |
|---|---|
| "¿Cómo estuvo el OEE el mes pasado?" | Plant Snapshot — Last 30 days |
| "Cuáles son las peores máquinas en 2024?" | Critical Machines — 2024 |
| "Dame el FPY del VSM Beta" | FPY by VSM — Beta |
| "Show me the speed vs quality tradeoff" | Speed vs Quality Tradeoff |
| "What's the MTBF risk for Alpha?" | MTBF Fleet — Alpha |
| "Dame el reporte de hoy" | Daily KPI Report |

### Period expressions understood

| You say | Resolves to |
|---|---|
| "el mes pasado", "last month", "últimos 30 días" | `30d` |
| "esta semana", "last 7 days" | `7d` |
| "últimos 3 meses", "last quarter" | `90d` |
| "el año pasado", "2023", "in 2024" | `2023` / `2024` |
| (nothing specified) | `30d` — default |

### How the response looks

After each natural language answer the bot shows a **one-sentence summary** followed by the full formatted result, then returns the main menu buttons so you can continue exploring.

### Requirement

Ollama must be installed and llama3.2 must be pulled:
```bash
ollama pull llama3.2   # one-time, ~2 GB
```
Ollama starts automatically when you install it on Windows — no extra command needed.

---

## Navigation Tips

- Every result screen shows the **main menu buttons** at the bottom — one tap to start a new query
- `/menu` resets to the main menu from anywhere
- `/status` skips all menus and gives you the plant snapshot instantly — useful for a quick morning check
- You can switch between buttons and natural language at any point in the conversation

---

## Running the Bot

```bash
# From the project root
python -m bot.bot
```

The bot trains all 7 ML models on startup (~30 sec), then begins listening for messages. Keep the terminal open while using it. Ollama runs in the background automatically.

---

*LozanoLsa · Turning Operations into Predictive Systems*
