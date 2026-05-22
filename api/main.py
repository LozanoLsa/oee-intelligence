"""
api/main.py — OEE Intelligence API
FastAPI backend exposing all 7 ML models as REST endpoints.

Run:
    uvicorn api.main:app --reload --port 8000

Docs:
    http://localhost:8000/docs      ← Swagger UI (interactive)
    http://localhost:8000/redoc     ← ReDoc
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import data_loader as dl
from api.routes import availability, performance, quality
from api.schemas import HealthResponse


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load data and train all models once on startup."""
    print("OEE API: loading data and training models…")
    dl.load_and_train()
    print("OEE API: ready.")
    yield
    # cleanup on shutdown (nothing needed)


app = FastAPI(
    title="OEE Intelligence API",
    description=(
        "REST API exposing the 7 ML models from the OEE Dashboard.\n\n"
        "**Models:**\n"
        "- **A** — Failure type prediction (RandomForest Classifier)\n"
        "- **B** — Recency-weighted MTBF / MTTR per machine\n"
        "- **C** — Performance temporal evolution (VSM × Year, Area × Month deviation)\n"
        "- **D** — Weekly production forecast (RandomForest Regressor)\n"
        "- **E** — First Pass Yield by VSM and machine\n"
        "- **F** — Speed vs Quality tradeoff scatter\n"
        "- **G** — Defect risk predictor by Shift × Product\n\n"
        "Designed to power Telegram/Slack alerts (Phase 8) and natural language "
        "queries (Phase 9) over manufacturing OEE data."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

# Allow Streamlit dashboard (localhost:8501) and future frontends to call the API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8501", "http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(availability.router, prefix="/api/v1")
app.include_router(performance.router,  prefix="/api/v1")
app.include_router(quality.router,      prefix="/api/v1")


# ── Health check ──────────────────────────────────────────────────────────────
@app.get("/health", response_model=HealthResponse, tags=["Health"])
def health():
    """Quick liveness check — confirms models are loaded and data row count."""
    loaded = dl.orders is not None
    rows   = len(dl.orders) if loaded else 0
    return HealthResponse(
        status="ok" if loaded else "loading",
        models_loaded=loaded,
        data_rows=rows,
    )


@app.get("/", tags=["Health"])
def root():
    return {
        "service": "OEE Intelligence API",
        "version": "1.0.0",
        "docs": "/docs",
        "endpoints": {
            "availability": ["/api/v1/availability/predict",
                             "/api/v1/availability/mtbf",
                             "/api/v1/availability/mtbf/{machine_id}"],
            "performance":  ["/api/v1/performance/evolution/vsm-year",
                             "/api/v1/performance/evolution/area-monthly",
                             "/api/v1/performance/forecast"],
            "quality":      ["/api/v1/quality/fpy",
                             "/api/v1/quality/tradeoff",
                             "/api/v1/quality/risk"],
        },
    }
