from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pathlib import Path
import os

from .routes.timetable_routes import router as timetable_router

app = FastAPI(
    title="University Timetable Optimizer API",
    description="SC05 M1 Capstone: Heuristic Baseline vs Genetic Algorithm for Automated University Timetabling",
    version="1.0.0"
)

# Configure CORS for local development and frontend access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def disable_static_cache(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response

# Register API routes
app.include_router(timetable_router)

@app.get("/api/health")
def health_check():
    return {
        "status": "healthy",
        "service": "University Timetable Optimizer API",
        "version": "1.0.0",
        "stage": "SC05 M1 Capstone"
    }

# Optionally serve frontend static files if directory exists
frontend_dir = Path(__file__).resolve().parent.parent.parent / "frontend"
if frontend_dir.exists():
    app.mount("/static", StaticFiles(directory=str(frontend_dir)), name="static")

@app.get("/")
def root():
    return {
        "message": "University Timetable Optimizer Backend is active.",
        "documentation": "/docs",
        "health": "/api/health",
        "data_endpoint": "/api/data",
        "frontend_url": "/static/index.html"
    }
