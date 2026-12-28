# UniOptima AI — Phase 1: Production Foundation Upgrade Plan

## 1. Existing Repository Audit Summary

- **Frontend:** Vanilla HTML/CSS/JS dashboard (`frontend/index.html`, `css/style.css`, `js/app.js`) with Galgotias University branding, 4 timetable view modes, 5 dynamic filters, Chart.js analytics, PDF/CSV exports, and floating AI Assistant.
- **Backend:** FastAPI (`backend/app/main.py`, `routes/timetable_routes.py`) with Greedy Baseline (`baseline_scheduler.py`), Multi-Objective GA (`genetic_algorithm.py`), two-tier feasibility-first fitness (`fitness.py`), constraint validator (`constraint_validator.py`), constraint repair (`constraint_repair.py`), analytics (`analytics.py`), benchmark (`benchmark.py`), ANN predictor (`ann_predictor.py`), and AI assistant (`ai_assistant.py`).
- **Identified Gaps Addressed in Phase 1:**
  1. **Ephemeral in-memory state** (`latest_schedule`, `_SESSION_STORE`) lost on server restart → Replaced with PostgreSQL + SQLAlchemy 2.0 ORM + Alembic migrations (with automatic SQLite fallback for zero-config local tests when `DATABASE_URL` points to SQLite).
  2. **No authentication / insecure frontend-supplied `user_role`** → Replaced with Argon2id password hashing, JWT access + refresh tokens, server-side RBAC (`admin`, `faculty`, `student`), rate limiting, and institution/user data isolation.
  3. **Scheduling & constraint enhancements** → Add overlapping time-interval detection, duration-based faculty workload, consecutive lab/class limits, lunch break & holiday checks, locked assignments, and equipment requirements while preserving Greedy, GA, Fitness, Repair, and ANN.
  4. **No timetable lifecycle/versioning or async job tracking** → Add `Draft → Under Review → Approved → Published → Archived` lifecycle, persistent versions, version diff/compare, restore, and background optimization jobs.
  5. **AI assistant security** → Bind AI assistant identity strictly to verified JWT user, enforce RBAC, require admin confirmation for schedule mutations, and write persistent `audit_logs`.

## 2. Incremental Implementation Milestones

1. **Database Layer (`backend/app/database/session.py`, `backend/app/models/db_models.py`, `alembic/`):** 18 relational tables (`universities`, `departments`, `academic_semesters`, `users`, `roles`, `faculty`, `faculty_availability`, `students`, `cohorts`, `courses`, `classrooms`, `laboratories`, `timeslots`, `timetables`, `timetable_assignments`, `optimization_jobs`, `timetable_versions`, `audit_logs`) + CSV/Excel importer & seed bootstrap.
2. **Security & Auth (`backend/app/core/config.py`, `backend/app/security/auth.py`, `backend/app/routes/auth_routes.py`):** Argon2id hashing, JWT access/refresh tokens, login/logout/refresh/change-password/reset-password, RBAC dependencies, auth rate limiter.
3. **Timetable Persistence, Versioning, Jobs & Academic CRUD (`backend/app/routes/v1_routes.py`):** Lifecycle transitions, version compare/restore, background `ThreadPoolExecutor` optimization jobs, paginated CRUD for courses/faculty/rooms/cohorts, CSV/Excel preview & validated import.
4. **Scheduling & AI Assistant Hardening:** Overlapping interval validator, duration-based workload, locked slot support, and JWT-authenticated AI assistant with audit logging.
5. **Frontend Integration (`frontend/index.html`, `css/style.css`, `js/app.js`):** Login modal/screen, logout, user profile badge, role-based navigation, session-expiry handling, and Saved Timetable History panel.
6. **Testing, Docker Compose (with PostgreSQL), CI/CD & Documentation:** Full pytest suite + `CHANGELOG.md`, `ARCHITECTURE.md`, `DATABASE_SCHEMA.md`, `SECURITY.md`, `TEST_REPORT.md`, `PHASE_1_COMPLETION_REPORT.md`.
