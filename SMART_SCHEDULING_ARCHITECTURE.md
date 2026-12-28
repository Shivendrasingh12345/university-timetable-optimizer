# Smart Scheduling Architecture — UniOptima AI (Phase 3)

## Database Extensions (Migration `0002_phase3_smart_scheduling.py`)
Added 10 relational tables to the Phase 1 18-table schema (28 total tables):
- `faculty_leave_requests`, `resource_unavailability`, `rescheduling_requests`, `rescheduling_proposals`
- `timetable_changes` (undo/redo history), `timetable_locks`, `academic_calendar_events`, `scheduling_templates`
- `notifications` (unique `(user_id, idempotency_key)`), `substitute_faculty_assignments`

## Backend Engine (`backend/app/services/smart_scheduling_engine.py`)
- **Structured Conflict Detector**: Classifies hard vs soft violations, generates deterministic conflict IDs (`CNF-001`), affected resources, explanations, and suggested resolutions; sets `can_publish = (hard_violations == 0)`.
- **Substitute Faculty Recommender**: Filters out busy/overloaded faculty and ranks eligible substitutes (0–100) using department match and remaining workload headroom.
- **Automatic Rescheduler**: Minimal-disruption strategy (`substitute_faculty` = 1.0, `room_reassignment` = 1.5, `time_slot_move` = 2.5); never silently drops classes and explicitly reports unresolved locked/infeasible sessions.
- **Incremental Optimizer**: Optimizes only targeted day/cohort/faculty scope while preserving unaffected and locked assignments.

## API & Frontend Integration
- REST APIs at `/api/v1/scheduling/*` (`backend/app/routes/phase3_routes.py`) with optimistic locking (`expected_version`), atomic DB transactions, RBAC, and audit logging.
- React UI at `/app/smart-scheduling` (`frontend-app/src/pages/SmartSchedulingCenterPage.tsx`) with Conflict Resolver, Faculty Leaves, Auto Rescheduler, Room Availability, Academic Calendar, Smart Recommendations, and Undo/Redo controls.
