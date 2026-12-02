# Production Deployment Guide

This guide explains how to deploy the **University Timetable Optimizer** locally with Docker and to a free cloud platform (**Render** or **Railway**).

---

## 1. Environment Variables

Copy `.env.example` to `.env` for local runs (never commit `.env` or secrets):

```env
APP_ENV=production
APP_VERSION=2.0.0
LOG_LEVEL=INFO
PORT=8000
ALLOWED_ORIGINS=https://university-timetable-optimizer.onrender.com,http://localhost:8000
```

---

## 2. Local Deployment with Docker Compose

Ensure Docker Desktop is installed and running, then execute:

```bash
docker compose up --build
```

- **Web Dashboard:** `http://127.0.0.1:8000/static/index.html`
- **Health Check:** `http://127.0.0.1:8000/health`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`

The container runs as a non-root user (`appuser`), includes an automatic `HEALTHCHECK` on `/health`, and mounts `./results:/app/results` for persistent benchmark outputs.

---

## 3. Cloud Deployment on Render (Free Tier)

The repository includes a pre-configured `render.yaml` Blueprint:

1. Push your approved code to `main` on GitHub.
2. Sign in to [Render](https://render.com) and click **New + → Blueprint**.
3. Connect your GitHub repository (`Shivendrasingh12345/university-timetable-optimizer`).
4. Render automatically detects `render.yaml`:
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `uvicorn backend.app.main:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path:** `/health`
   - **Plan:** `free` (HTTPS enabled automatically)
5. Update `ALLOWED_ORIGINS` in the Render Dashboard to your exact assigned Render HTTPS URL (e.g., `https://<your-service>.onrender.com`).
6. *(Optional — Automated CD)* Copy your **Render Deploy Hook URL** from **Settings → Deploy Hook** and add it to GitHub under **Settings → Secrets and variables → Actions → New repository secret** as `RENDER_DEPLOY_HOOK_URL`. Future merges to `main` will automatically test and deploy via `.github/workflows/deploy.yml`.

---

## 4. Security & Reliability Checklist

- Non-root Docker runtime (`appuser`)
- Environment-restricted CORS (`ALLOWED_ORIGINS`)
- Global safe error handler (no stack traces leaked to HTTP clients)
- Structured logging via Python `logging` (`LOG_LEVEL`)
- Dependency vulnerability auditing (`pip-audit`) in CI
- `.env` and secret files excluded via `.gitignore` and `.dockerignore`
- Frontend dynamically resolves `API_BASE = window.location.origin` in production (zero hardcoded localhost URLs)
