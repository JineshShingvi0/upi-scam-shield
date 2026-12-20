import logging
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi.responses import FileResponse, JSONResponse, Response

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api.routes_reports import router as reports_router
from app.api.routes_scan import router as scan_router
from app.core.config import get_settings
from app.core.database import close_db_pool, init_db_pool
from app.core.redis_client import check_rate_limit, close_redis, init_redis
from app.services.gemini_service import GeminiDeepAnalyzer
from app.services.ml_classifier import MLScamClassifier
from app.services.scan_orchestrator import ScanOrchestrator

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("upi_scam_shield")

FRONTEND_DIR = Path(__file__).resolve().parents[2] / "frontend"
settings = get_settings()

# Content Security Policy scoped strictly to required CDNs, Supabase, and Google Sign-In
CSP_POLICY = "; ".join([
    "default-src 'self'",
    "script-src 'self' 'unsafe-inline' https://cdn.tailwindcss.com https://cdn.jsdelivr.net https://accounts.google.com https://unpkg.com",
    "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://accounts.google.com",
    "font-src 'self' https://fonts.gstatic.com",
    "img-src 'self' data: https://*.googleusercontent.com",
    f"connect-src 'self' {settings.SUPABASE_URL.rstrip('/')} https://accounts.google.com",
    "connect-src 'self' https://potjtfgopxhnxptcqsdu.supabase.co https://accounts.google.com https://unpkg.com; "
    "frame-src https://accounts.google.com",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
])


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


app = FastAPI(
    title="UPI Scam Shield API (PS-3)",
    version="1.1.0",
    # Disable interactive Swagger/ReDoc & OpenAPI schema in production
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None if settings.is_production else "/redoc",
    openapi_url=None if settings.is_production else "/openapi.json",
    lifespan=lifespan,
)

# Restrict Host header in production
if settings.is_production and settings.trusted_hosts:
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.trusted_hosts)

# Strict CORS: explicit origins only, tight methods and headers, no wildcard credentials
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_and_audit_middleware(request: Request, call_next):
    req_id = uuid.uuid4().hex[:12]
    request.state.request_id = req_id
    t0 = time.perf_counter()

    # Global coarse IP rate limit (Layer 2 outer shield: 120 req/min per IP)
    if request.url.path.startswith("/api/"):
        ip = request.headers.get("x-forwarded-for", "").split(",")[0].strip() or (
            request.client.host if request.client else "unknown"
        )
        if not check_rate_limit(f"global:{ip}", limit=120, window_seconds=60):
            return JSONResponse(
                status_code=429,
                content={"detail": "Global rate limit exceeded. Slow down and retry shortly.", "request_id": req_id},
            )

    response = await call_next(request)
    elapsed_ms = int((time.perf_counter() - t0) * 1000)

    # Safe structured log: method, path, status, latency, request_id ONLY (zero PII, tokens, or payloads)
    logger.info(
        "request_id=%s method=%s path=%s status=%s latency_ms=%s",
        req_id,
        request.method,
        request.url.path,
        response.status_code,
        elapsed_ms,
    )

    # Browser Security Headers
    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=(self)"
    response.headers["Content-Security-Policy"] = CSP_POLICY

    if settings.is_production or request.headers.get("x-forwarded-proto") == "https":
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"

    return response


@app.exception_handler(Exception)
async def sanitized_exception_handler(request: Request, exc: Exception):
    """Never expose raw Python stack traces to clients."""
    req_id = getattr(request.state, "request_id", uuid.uuid4().hex[:12])
    logger.error(
        "Unhandled server error request_id=%s path=%s error_type=%s",
        req_id,
        request.url.path,
        type(exc).__name__,
    )
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Reference the request_id if reporting.", "request_id": req_id},
    )


app.include_router(scan_router)
app.include_router(reports_router)


@app.api_route("/api/health", methods=["GET", "HEAD"], tags=["Health"])
def health_check():
    return {"status": "ok", "service": "upi-scam-shield"}


FAVICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">'
    '<rect width="64" height="64" rx="16" fill="#059669"/>'
    '<path d="M32 12l16 7v12c0 11-7 19-16 22-9-3-16-11-16-22V19l16-7z" fill="#ffffff"/>'
    '<path d="M25 32l5 5 10-11" fill="none" stroke="#059669" stroke-width="4.5" stroke-linecap="round" stroke-linejoin="round"/>'
    '</svg>'
)


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(content=FAVICON_SVG, media_type="image/svg+xml")


@app.get("/", include_in_schema=False)
def serve_index():
    index_file = FRONTEND_DIR / "index.html"
    if index_file.exists():
        return FileResponse(index_file)
    return {"message": "UPI Scam Shield API is live."}


@app.get("/dashboard", include_in_schema=False)
def serve_dashboard():
    dash_file = FRONTEND_DIR / "dashboard.html"
    if dash_file.exists():
        return FileResponse(dash_file)
    return {"message": "Dashboard not found."}

@app.get("/manifest.json", include_in_schema=False)
def serve_manifest():
    manifest_file = FRONTEND_DIR / "manifest.json"
    if manifest_file.exists():
        return FileResponse(manifest_file, media_type="application/manifest+json")
    return JSONResponse(status_code=404, content={"detail": "Manifest not found"})


@app.get("/sw.js", include_in_schema=False)
def serve_service_worker():
    sw_file = FRONTEND_DIR / "sw.js"
    if sw_file.exists():
        return FileResponse(
            sw_file,
            media_type="application/javascript",
            headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"},
        )
    return JSONResponse(status_code=404, content={"detail": "Service worker not found"})


if (FRONTEND_DIR / "css").exists():
    app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css")
if (FRONTEND_DIR / "js").exists():
    app.mount("/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="js")
if (FRONTEND_DIR / "css").exists():
    app.mount("/css", StaticFiles(directory=FRONTEND_DIR / "css"), name="css")
if (FRONTEND_DIR / "js").exists():
    app.mount("/js", StaticFiles(directory=FRONTEND_DIR / "js"), name="js")
if (FRONTEND_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIR / "assets"), name="assets")
