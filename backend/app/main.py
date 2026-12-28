import logging
import os
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from .database.db_importer import seed_default_data
from .database.session import SessionLocal, init_db
from .routes.auth_routes import router as auth_router
from .routes.phase3_routes import router as phase3_router
from .routes.phase4_routes import router as phase4_router
from .routes.phase5_routes import router as phase5_router
from .routes.timetable_routes import router as timetable_router
from .routes.v1_routes import router as v1_router

# Structured application logging
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
APP_ENV = os.getenv("APP_ENV", "development").lower()
APP_VERSION = os.getenv("APP_VERSION", "2.0.0")

logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("university_timetable_optimizer")

OPENAPI_TAGS = [
    {"name": "Health", "description": "Application health and readiness monitoring endpoints."},
    {"name": "Authentication", "description": "JWT authentication, Argon2id password management, and RBAC session endpoints."},
    {"name": "Production API v1", "description": "Persistent PostgreSQL timetables, lifecycle & versioning, async optimization jobs, validated CSV/Excel imports, academic CRUD, and audit logs."},
    {"name": "Timetable", "description": "Datasets, Greedy & Genetic Algorithm scheduling, timetable filtering, analytics, AI assistant, and PDF/CSV exports."},
]

app = FastAPI(
    title="University Timetable Optimizer API",
    description=(
        "Production academic scheduling platform powered by **PostgreSQL + SQLAlchemy**, "
        "**JWT + Argon2id RBAC**, deterministic **Greedy Baseline Heuristic**, "
        "**Multi-Objective Genetic Algorithm** with constraint repair, real-time analytics, "
        "an authenticated AI Timetable Assistant, and filtered PDF/CSV exports."
    ),
    version=APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    openapi_tags=OPENAPI_TAGS,
)

# Environment-driven CORS configuration
raw_origins = os.getenv("ALLOWED_ORIGINS", "").strip()
if raw_origins:
    allowed_origins = [o.strip() for o in raw_origins.split(",") if o.strip()]
elif APP_ENV == "production":
    allowed_origins = [
        "https://university-timetable-optimizer.onrender.com",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ]
else:
    allowed_origins = ["*"]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=False if "*" in allowed_origins else True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization", "Accept"],
)


@app.middleware("http")
async def disable_static_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


@app.exception_handler(Exception)
async def safe_global_exception_handler(request: Request, exc: Exception):
    logger.exception("Unhandled server error on %s %s", request.method, request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "success": False,
            "detail": "An unexpected internal error occurred. Please retry or check server logs.",
        },
    )


# Register API routes
app.include_router(auth_router)
app.include_router(v1_router)
app.include_router(phase3_router)
app.include_router(phase4_router)
app.include_router(phase5_router)
app.include_router(timetable_router)


@app.on_event("startup")
def _startup_initialize_database():
    """Initialize relational tables and idempotently seed default university, roles, and users."""
    try:
        init_db()
        db = SessionLocal()
        try:
            seed_default_data(db)
        finally:
            db.close()
        logger.info("UniOptima AI database initialized and seeded.")
    except Exception as exc:
        logger.warning("Database startup initialization skipped or failed: %s", exc)


def _health_payload():
    return {
        "status": "healthy",
        "service": "University Timetable Optimizer API",
        "version": APP_VERSION,
        "environment": APP_ENV,
    }


@app.get(
    "/health",
    tags=["Health"],
    summary="Application Health Check",
    responses={200: {"description": "Service is healthy and ready to accept requests."}},
)
def health_check_root():
    return _health_payload()


@app.get(
    "/api/health",
    tags=["Health"],
    summary="API Health Check",
    responses={200: {"description": "API is healthy and ready to accept requests."}},
)
def health_check():
    return _health_payload()


# Serve frontend static files
frontend_dir = Path(__file__).resolve().parent.parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")


@app.get("/", tags=["Health"], summary="Service Root", response_model=None)
def root(request: Request = None):  # type: ignore[assignment]
    if request is not None:
        accept = (request.headers.get("accept") or "").lower()
        if "text/html" in accept or ("application/json" not in accept and ("*/*" in accept or not accept)):
            return RedirectResponse(url="/static/index.html", status_code=307)
    return {
        "message": "University Timetable Optimizer Backend is active.",
        "version": APP_VERSION,
        "documentation": "/docs",
        "redoc": "/redoc",
        "openapi": "/openapi.json",
        "health": "/health",
        "api_health": "/api/health",
        "data_endpoint": "/api/data",
        "frontend_url": "/static/index.html",
    }
