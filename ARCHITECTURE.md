# System Architecture — UniOptima AI

## Overview
UniOptima AI is a layered, multi-tenant academic scheduling platform built with **FastAPI**, **SQLAlchemy 2.0**, **PostgreSQL** (with SQLite local fallback), **Vanilla HTML/CSS/JavaScript**, and a dual-algorithm optimization engine (**Greedy Baseline** + **Multi-Objective Genetic Algorithm** + **ANN Quality Predictor**).

## Backend Modules (`backend/app/`)
- `core/config.py`: Centralized environment-driven configuration (`DATABASE_URL`, JWT settings, rate limits, seed defaults).
- `database/session.py`: SQLAlchemy 2.0 engine, session factory, transactional `get_db()`, and `init_db()`.
- `database/db_importer.py`: Idempotent university/role/user seeding and validated CSV/Excel (`.xlsx`) import pipeline.
- `models/db_models.py`: 18 relational ORM tables with foreign keys, composite unique constraints, and indexes.
- `security/auth.py`: Argon2id password hashing, JWT access/refresh tokens, JTI revocation, sliding-window rate limiting, RBAC dependencies, and immutable `audit_logs` writer.
- `routes/auth_routes.py`: `/api/v1/auth/*` authentication and password management endpoints.
- `routes/v1_routes.py`: `/api/v1/*` academic CRUD, validated imports, persistent timetables, lifecycle & version control, async optimization jobs, audit logs, and secured AI assistant endpoints.
- `routes/timetable_routes.py`: Backward-compatible `/api/*` endpoints for Greedy/GA scheduling, analytics, ANN prediction, and CSV/PDF exports.
- `validators/advanced_constraints.py`: Production constraint evaluator (overlapping time intervals, duration-based faculty workload, lunch breaks, holidays, max consecutive classes, equipment matching, locked assignments).
- `services/`: Preserved Greedy scheduler, Genetic Algorithm, Fitness Evaluator, Constraint Repair, Analytics, and Benchmark engine.

## Frontend (`frontend/`)
- Preserves the existing Galgotias University / UniOptima dashboard (`index.html`, `css/style.css`, `js/app.js`).
- `js/auth_ui.js`: Modular JWT login/logout, RBAC navigation visibility, 401 session-expiration handler, and Saved Timetable History modal.
