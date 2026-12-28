# Database Schema — UniOptima AI (18 Relational Tables)

Managed via **SQLAlchemy 2.0 ORM** (`backend/app/models/db_models.py`) and **Alembic** (`alembic/versions/0001_initial_schema.py`).

| # | Table Name | Purpose & Key Constraints |
|---|------------|---------------------------|
| 1 | `universities` | Multi-tenant institution root (`code` unique) |
| 2 | `departments` | Academic departments (`UQ(university_id, code)`) |
| 3 | `academic_semesters` | Semesters & `holidays_json` (`UQ(university_id, code)`) |
| 4 | `roles` | Authoritative RBAC roles: `admin`, `faculty`, `student` |
| 5 | `users` | Authenticated accounts (`email` unique, Argon2id `password_hash`, `university_id`, `role_id`) |
| 6 | `faculty` | Faculty records, `max_hours_per_week`, `max_consecutive_classes` |
| 7 | `faculty_availability` | Per-day/time availability slots (`UQ(faculty_id, day, start_time)`) |
| 8 | `cohorts` | Student sections/cohorts and `size` |
| 9 | `students` | Student enrollment linked to `users` and `cohorts` |
| 10 | `classrooms` | Rooms, `capacity`, `is_lab`, `building`, `equipment_json` |
| 11 | `laboratories` | Specialized lab metadata (`classroom_id` unique) |
| 12 | `courses` | Courses with `credits`, `weekly_sessions`, `session_duration_minutes`, `requires_lab`, `consecutive_sessions` |
| 13 | `timeslots` | Validated time slots with `duration_minutes`, `is_lunch_break`, `is_holiday` |
| 14 | `timetables` | Persistent schedules with lifecycle `status`, `current_version`, `fitness_score`, `hard_violations_count`, `parameters_json` |
| 15 | `timetable_assignments` | Individual scheduled sessions with `is_locked` flag and `(timetable_id, day)` index |
| 16 | `optimization_jobs` | Async Greedy/GA job queue (`status`, `parameters_json`, `result_timetable_id`, `metrics_json`, `error_message`) |
| 17 | `timetable_versions` | Immutable version snapshots (`UQ(timetable_id, version_number)`, `assignments_snapshot_json`) |
| 18 | `audit_logs` | Immutable security & scheduling audit trail (`university_id`, `user_id`, `action`, `resource_type`, `resource_id`, `details_json`) |
