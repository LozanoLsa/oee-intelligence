# OEE Intelligence Dashboard

**Full-stack manufacturing analytics — OEE decomposition, predictive ML, and quality intelligence in a single Streamlit app.**

[![Python](https://img.shields.io/badge/Python-3.10+-blue.svg)](https://python.org)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.32+-red.svg)](https://streamlit.io)
[![Plotly](https://img.shields.io/badge/Plotly-5.18+-purple.svg)](https://plotly.com)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-1.4+-orange.svg)](https://scikit-learn.org)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)

---

## Business Problem

Manufacturing plants track OEE as a top-line KPI, but most dashboards stop at the number. When a machine drops from 82% to 74% OEE across a quarter, operators need to know **which component failed** (Availability, Performance, or Quality), **when** the decline started, **why** it happened, and **what action to take before the next shift**.

This dashboard answers all four questions — and then predicts the next failure before it happens.

---

## What It Does

Six tabs across two groups:

### 📊 Monitor

| Tab | What you see |
|-----|-------------|
| **📊 Overview** | Plant-floor KPI cards, OEE by VSM, live shift status for selected machine |
| **📡 Operations** | Shift-level Gantt timeline, SCADA readings, operator notes, open work orders |
| **📅 History** | 3-year OEE trend, downtime Pareto, shift/year comparison, gap-to-target analysis |

### 🤖 AI Intelligence

| Tab | What you see |
|-----|-------------|
| **🤖 AI · Availability** | Model A: next-failure probability with department-specific action cards · Model B: recency-weighted MTBF/MTTR with Exponential Sample Size confidence |
| **⚡ AI · Performance** | Model C: temporal evolution heatmaps (VSM × Year, Area monthly trend, pre-PM degradation curve) · Model D: weekly production forecast with fleet compliance table |
| **⭐ AI · Quality** | Model E: FPY by VSM + fleet defect ranking · Model F: Speed vs Quality scatter (Fast & Clean / Fast & Dirty quadrants) · Model G: defect risk heatmap by Shift × Product |

---

## ML Models

| Model | Type | Target | Features |
|-------|------|--------|----------|
| **A** | RandomForest Classifier | Next failure event type | Failures 30d, OEE 7d, days since PM, shift, machine age |
| **B** | Exponential decay MTBF | MTBF / MTTR per machine | Time-weighted failure history (half-life = 180 days) |
| **C** | Historical decomposition | Performance temporal evolution | VSM × Year, Area × Month, Days since PM |
| **D** | RandomForest Regressor | Expected units / week | DOW, shift, machine, product, month |
| **E** | Aggregation | First Pass Yield by VSM | ScrapQty / ActualQty per machine |
| **F** | Scatter analysis | Performance vs Quality tradeoff | Machine-level averages |
| **G** | RandomForest Regressor | Defect rate by Shift × Product | Shift, DOW, machine, product, is_night |

---

## OEE Formula — Enforced at Every Row

```
OEE = Availability × Performance × Quality

Availability  = Operating Time / Planned Time
Performance   = (Actual Qty × Ideal Cycle Time) / Operating Time
Quality       = Good Qty / Actual Qty
```

Every production order computes A, P, Q first and derives OEE from them.
This is not a chart collection — it is a mathematically consistent system.

---

## Plant Structure

Three independent VSM production lines:

```
┌──────────────────────────────────────────────────────────┐
│               FINISHED GOODS WAREHOUSE                   │
├───────────────┬───────────────┬──────────────────────────┤
│  Assembly     │  Assembly     │  Assembly                │
│  Alpha        │  Beta         │  Gamma                   │
├───────────────┼───────────────┼──────────────────────────┤
│  Painting     │  Painting     │  Painting                │
├───────────────┼───────────────┼──────────────────────────┤
│  Machining    │  Machining    │  Machining               │
├───────────────┴───────────────┴──────────────────────────┤
│                RAW MATERIALS WAREHOUSE                   │
└──────────────────────────────────────────────────────────┘
    VSM Alpha        VSM Beta         VSM Gamma
```

35 machines · 3 value streams · 3 areas (Machining, Painting, Assembly) · 3 shifts

---

## How to Run

### 1. Clone the repository

```bash
git clone https://github.com/your-username/OEE-Dashboard.git
cd OEE-Dashboard
```

### 2. Install dependencies

```bash
pip install -r requirements.txt
```

### 3. Place your data files

Export the following CSV files from your MES / CMMS / SCADA and place them in `data/`:

```
data/
├── Ordenes_Produccion_OEE.csv     # Production orders (one row per machine/shift)
├── Paros_Eventos_OEE.csv          # Downtime events
├── Hourly_Snapshots_OEE.csv       # Hourly OEE snapshots
├── Maquinas_OEE.csv               # Machine master
├── Productos_OEE.csv              # Product / SKU master
├── Catalogo_Paros_OEE.csv         # Downtime type catalog
├── SCADA_Signals_OEE.csv          # Sensor readings per order
├── Operator_Notes_OEE.csv         # Shift notes
├── Work_Orders_OEE.csv            # Maintenance work orders
└── Calendario_OEE.csv             # Shift calendar
```

> See [`oee_data_dictionary.md`](oee_data_dictionary.md) for the full schema — column names, types, units, and business rules for each table.

### 4. Launch the dashboard

```bash
streamlit run app.py
```

Opens at `http://localhost:8501`

---

## Data Sources

The dashboard reads directly from CSV exports. Typical source systems:

| Table | Source system |
|-------|--------------|
| `Ordenes_Produccion_OEE` | MES (Ignition, Wonderware, Opcenter) |
| `Paros_Eventos_OEE` | MES downtime module or CMMS |
| `Hourly_Snapshots_OEE` | MES historian or OEE tracker |
| `Maquinas_OEE` | ERP equipment master (SAP PM, Maximo) |
| `SCADA_Signals_OEE` | SCADA historian (FactoryTalk, WinCC) |
| `Operator_Notes_OEE` | MES shift log or paper digitization |
| `Work_Orders_OEE` | CMMS corrective/preventive WOs |

If your plant does not have a MES yet, an Excel shift report with columns:
`Date / Shift / MachineID / PlannedTime_min / DowntimeMin / PlannedQty / ActualQty / GoodQty`
is sufficient to populate the core tables and run the dashboard.

---

## How to Run the Telegram Bot (Phases 8–9)

### Prerequisites

1. **Create a bot** in Telegram via [@BotFather](https://t.me/botfather) → `/newbot` → copy the token
2. **Install Ollama** from [ollama.com/download](https://ollama.com/download) (Windows/Mac/Linux)
3. **Pull the language model** (one-time, ~2 GB):
   ```bash
   ollama pull llama3.2
   ```
4. **Configure `.env`** in the project root (copy from `.env.example`):
   ```
   TELEGRAM_TOKEN=your_bot_token_from_botfather
   TELEGRAM_CHAT_ID=your_telegram_user_id
   ```

### Run the bot

```bash
python -m bot.bot
```

The bot trains all 7 ML models on startup (~30 sec), then begins listening. Keep the terminal open while using it. Ollama runs automatically in the background after installation — no separate command needed.

### Two ways to interact

| Mode | How | Example |
|------|-----|---------|
| **Button menus** | Tap a category → follow the button tree | `📊 Overview → 🏭 Plant Snapshot → Last 30 days` |
| **Natural language** | Type freely in any language | *"¿Cómo estuvo el OEE de Beta el mes pasado?"* |

Both modes return real data from the same 7 ML models. Button mode is exact; NL mode is conversational.

### Bot commands

| Command | Description |
|---------|-------------|
| `/start` | Open main menu |
| `/menu` | Return to main menu from anywhere |
| `/status` | Quick plant snapshot (last 30 days) |
| `/alerts` | Toggle the daily 08:00 KPI report on/off |

> See [`BOT_GUIDE.md`](BOT_GUIDE.md) for the full query reference with sample outputs.

---

## How to Run the API (Phase 7)

### 1. Start the API server

```bash
uvicorn api.main:app --reload --port 8000
```

The API trains all 7 ML models on startup (~30 sec), then serves requests.

### 2. Interactive documentation

| URL | Description |
|-----|-------------|
| `http://localhost:8000/docs` | Swagger UI — try every endpoint live |
| `http://localhost:8000/redoc` | ReDoc — clean reference docs |
| `http://localhost:8000/health` | Liveness check |

### 3. Example calls

```bash
# Predict next failure type for a machine
curl -X POST http://localhost:8000/api/v1/availability/predict \
  -H "Content-Type: application/json" \
  -d '{"machine_id":"LINE_03","failures_30d":3,"days_since_pm":45}'

# Get MTBF fleet table (filter by VSM)
curl http://localhost:8000/api/v1/availability/mtbf?vsm=Beta

# Predict defect risk for a shift × product combination
curl -X POST http://localhost:8000/api/v1/quality/risk \
  -H "Content-Type: application/json" \
  -d '{"machine_id":"LINE_20","shift":"Night","product_id":"PROD_005","day_of_week":0}'
```

---

## Project Structure

```
OEE-Dashboard/
├── app.py                    # Streamlit dashboard — 6 tabs, 7 ML models
├── oee_data_dictionary.md    # Full schema documentation (10 tables)
├── BOT_GUIDE.md              # Telegram bot user guide (all queries + NL)
├── requirements.txt
├── .env.example              # Template — copy to .env and fill in tokens
├── .streamlit/
│   └── config.toml           # Dark theme configuration
├── api/                      # FastAPI backend (Phase 7)
│   ├── main.py               # App entry point, lifespan, CORS
│   ├── schemas.py            # Pydantic request/response models
│   ├── data_loader.py        # CSV loading + model training (shared state)
│   └── routes/
│       ├── availability.py   # Models A & B — failure prediction + MTBF
│       ├── performance.py    # Models C & D — evolution + forecast
│       └── quality.py        # Models E, F & G — FPY, tradeoff, risk
├── bot/                      # Telegram bot (Phases 8–9)
│   ├── bot.py                # Entry point — ConversationHandler + job queue
│   ├── handlers.py           # Button menu state machine (9 states)
│   ├── nl_handler.py         # Natural language via Ollama (llama3.2)
│   ├── queries.py            # Period-filtered data queries (11 functions)
│   ├── formatters.py         # Result → Telegram Markdown text
│   ├── keyboards.py          # InlineKeyboardMarkup builders
│   └── display.py            # DISPLAY_NAME map (avoids Streamlit import)
└── data/
    ├── Ordenes_Produccion_OEE.csv
    ├── Paros_Eventos_OEE.csv
    └── ...                   # 10 CSV files total
```

---

## Key Design Decisions

**Why a single `app.py`?**  
All ML models are trained on load via `@st.cache_data` — no separate training pipeline needed. The app trains once per session and caches results. For production scale (>1M rows), split into a `src/` ETL layer with a pre-trained model store.

**Why dark theme?**  
Manufacturing dashboards are often viewed on shop-floor monitors in low-light conditions. Dark backgrounds reduce eye fatigue and make color-coded KPIs (green/amber/red) pop.

**Why RandomForest over LSTM/XGBoost?**  
With 3 years × 35 machines × 3 shifts = ~100K rows, RandomForest gives interpretable results without overfitting risk. Feature importance is human-readable. LSTM becomes relevant at sensor-level (1-second) granularity with 18+ months of continuous streaming data.

**Why recency-weighted MTBF?**  
A machine that had 10 failures three years ago but zero in the last 6 months should have a different risk profile than one that just failed last week. Exponential decay with half-life = 180 days assigns higher weight to recent failures and surfaces the ESS (Effective Sample Size) as a confidence indicator.

---

## Roadmap

- [x] Phase 1: OEE decomposition dashboard (Availability, Performance, Quality)
- [x] Phase 2: Live operations view (Gantt, SCADA, shift notes, work orders)
- [x] Phase 3: Historical analytics (3-year trends, Pareto, shift/year comparison)
- [x] Phase 4: Predictive Availability (RandomForest classifier + recency-weighted MTBF)
- [x] Phase 5: Predictive Performance (temporal evolution, pre-PM degradation, weekly forecast)
- [x] Phase 6: Quality Intelligence (FPY by VSM, Speed vs Quality tradeoff, risk predictor)
- [x] Phase 7: FastAPI backend — expose models as REST endpoints
- [x] Phase 8: Telegram bot — button menus, 13 queries, daily KPI report at 08:00
- [x] Phase 9: Natural language interface — free-text queries via Ollama (llama3.2, fully local)
- [ ] Phase 10: Real-time SCADA integration (MQTT / OPC-UA → live dashboard)

---

*LozanoLsa · Turning Operations into Predictive Systems*
