# Changelog — UniOptima AI

## [3.0.0 — Phase 1 Production Foundation] - 2026-12-28
### Added
- **PostgreSQL + SQLAlchemy 2.0 + Alembic**: 18 relational tables (`universities`, `departments`, `academic_semesters`, `roles`, `users`, `faculty`, `faculty_availability`, `cohorts`, `students`, `classrooms`, `laboratories`, `courses`, `timeslots`, `timetables`, `timetable_assignments`, `optimization_jobs`, `timetable_versions`, `audit_logs`) with initial Alembic migration `0001_initial_schema`.
- **JWT + Argon2id Authentication & RBAC** (`/api/v1/auth/*`): Login, refresh rotation, logout revocation, password change, password reset workflow, sliding-window rate limiting, and server-side RBAC (`admin`, `faculty`, `student`) with public admin registration blocked.
- **Timetable Persistence, Lifecycle & Version Control** (`/api/v1/timetables/*`): Permanent storage, lifecycle workflow (`draft → under_review → approved → published → archived`), version snapshots, diff comparison, and version restore.
- **Async Background Optimization Jobs** (`/api/v1/jobs/*`): Non-blocking Greedy and Genetic Algorithm execution via `ThreadPoolExecutor` with persisted status and result summaries.
- **Validated CSV & Excel (`.xlsx`) Import** (`/api/v1/imports/{entity_type}/preview` and `/commit`): Pre-save validation for missing fields, duplicates, invalid capacities, bad time formats, and overlapping timeslots.
- **Advanced Scheduling Constraints** (`backend/app/validators/advanced_constraints.py`): Overlapping time interval checks, duration-based faculty workload, lunch break & holiday enforcement, max consecutive classes, equipment matching, and locked assignment protection.
- **Secured AI Assistant** (`/api/v1/assistant/chat`, `/api/v1/assistant/confirm`): JWT-authenticated, RBAC-scoped, prompt-injection-protected, constraint-validated, and audit-logged.
- **Frontend Auth & Saved History UI** (`frontend/js/auth_ui.js`): Login modal, user profile badge, logout, role-based navigation, 401 session-expiration handling, and saved timetable history modal.
- **Docker Compose with PostgreSQL**: Added `postgres:16-alpine` service with healthchecks and persistent `postgres_data` volume.
- **Automated Test Suite**: Added `backend/tests/test_phase1_production_foundation.py` (9 new tests; 18/18 total tests passing).
