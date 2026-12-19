from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes_reports import router as reports_router
from app.api.routes_scan import router as scan_router
from app.core.config import get_settings
from app.core.database import close_db_pool, init_db_pool
from app.core.redis_client import close_redis, init_redis
from app.services.gemini_service import GeminiDeepAnalyzer
from app.services.ml_classifier import MLScamClassifier
from app.services.scan_orchestrator import ScanOrchestrator

# Fixed: parents[2] points directly to the root 'upi-scam-shield/' folder
FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db_pool()
    init_redis()
    ml_model = MLScamClassifier()
    app.state.orchestrator = ScanOrchestrator(ml_classifier=ml_model)
    app.state.gemini = GeminiDeepAnalyzer()
    yield
    close_db_pool()
    close_redis()


settings = get_settings()
origins = (
    [o.strip() for o in settings.ALLOWED_ORIGINS.split(",")]
    if settings.ALLOWED_ORIGINS != "*"
    else ["*"]
)

app = FastAPI(
    title="UPI Scam Shield API (PS-3)",
    version="1.0.0",
    description="Sub-1-second hybrid UPI fraud detection with ML, Rules, Redis, Supabase, and Gemini 3.5 Flash-Lite.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(scan_router)
app.include_router(reports_router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "service": "upi-scam-shield"}


@app.get("/", include_in_schema=False)
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "UPI Scam Shield API is live! Open http://localhost:8000/docs to test it."}


@app.get("/dashboard", include_in_schema=False)
def serve_dashboard():
    dash_file = FRONTEND_DIR / "dashboard.html"
    if dash_file.exists():
        return FileResponse(dash_file)
    return {"message": "Dashboard UI coming in Phase 4."}


if (FRONTEND_DIR / "css").exists():
    app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css")
if (FRONTEND_DIR / "js").exists():
    app.mount("/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="js")
