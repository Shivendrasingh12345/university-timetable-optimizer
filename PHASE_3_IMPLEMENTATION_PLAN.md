# UniOptima AI — Phase 3 Implementation Plan
## Advanced Smart Scheduling and Dynamic Timetable Management

**Branch:** `feature/phase-3-smart-scheduling` (branched from `feature/phase-2-product-design`)

---

## 1. Verified Baseline (Phases 1 & 2)
- **Backend**: FastAPI with 18 SQLAlchemy 2.0 ORM tables, Alembic migration `0001_initial_schema`, Argon2id + JWT RBAC, persistent timetables + lifecycle + versions, Greedy & GA optimizers, ANN predictor, and 18/18 passing pytest tests.
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS SaaS application (`frontend-app/`) with 13 lazy-loaded pages, 4/4 passing Vitest tests, and clean production build.

---

## 2. Phase 3 Database Extensions (10 New Tables, Migration `0002`)
1. `faculty_leave_requests` — Faculty leave requests (full/partial day, reason, approval status separate from resolution status).
2. `resource_unavailability` — Classroom/lab unavailability, maintenance, reservation windows.
3. `rescheduling_requests` — Disruption tracking (leave, room outage, holiday, event).
4. `rescheduling_proposals` — Ranked, validated alternative schedules with disruption score & approval workflow.
5. `timetable_changes` — Undo/redo & audit history for draft timetable edits with optimistic version checks.
6. `timetable_locks` — Fine-grained locks (class, faculty, classroom, slot, cohort, day) with reason & expiration.
7. `academic_calendar_events` — Holidays, exams, workshops, department events (one-time & recurring).
8. `scheduling_templates` — Reusable weekly/exam/shortened-day scheduling templates.
9. `notifications` — In-app notifications with read/unread state & idempotency key.
10. `substitute_faculty_assignments` — Approved substitute faculty assignments with suitability score.

---

## 3. Core Engines & APIs (`/api/v1/scheduling/*`)
- **Real-time Conflict Detector & Resolver**: Categorized hard/soft conflicts with suggested ranked resolutions; blocks publishing with unresolved hard violations.
- **Automatic Rescheduling & Incremental Optimizer**: Minimal-disruption rescheduling for leaves, room outages, and holidays; preserves unaffected and locked sessions.
- **Substitute Faculty Recommender**: Transparent scoring by department/expertise, availability, and remaining workload capacity.
- **Interactive Drag-and-Drop Timetable Editor**: React drag-and-drop + keyboard-accessible editing, lock/unlock, undo/redo, real-time backend validation.
- **Smart Recommendations & Notifications**: Actionable recommendations (estimated vs measured) and targeted in-app notifications.
