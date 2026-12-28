# UniOptima AI — Phase 5 Implementation Plan
## University Management, Institutional Integrations and Commercial SaaS Features

**Branch:** `feature/phase-5-university-management` (branched from `feature/phase-4-advanced-ai`)

---

## 1. Verified Baseline (Phases 1–4)
- **Backend**: 31 relational tables across Alembic migrations `0001`–`0003`, JWT + Argon2id RBAC, Greedy + GA + OR-Tools CP-SAT + Hybrid/Pareto + 10-Agent Orchestrator + Neuro-Symbolic XAI + What-If Simulator + Policy RAG, 27/27 passing pytest tests.
- **Frontend**: React 18 + TypeScript + Vite + Tailwind CSS SaaS application (`frontend-app/`), 4/4 passing Vitest tests, clean production build.

---

## 2. Phase 5 Architecture & Deliverables
1. **12 New Relational Tables + Migration `0004_phase5_university_saas.py`** (43 total tables):
   - `campuses`, `academic_programs`, `exam_sessions`, `exam_assignments`, `student_seat_allocations`, `invigilator_assignments`, `attendance_sessions`, `attendance_records`, `resource_bookings`, `announcements`, `subscriptions`, `support_tickets`.
2. **Multi-Tenant SaaS & Super Admin Portal**:
   - `super_admin` role with platform-wide university & subscription management without unrestricted access to private tenant records.
   - Configurable `free` / `professional` / `enterprise` subscription entitlements enforced server-side.
3. **Examination Scheduling, Seating Allocation & Invigilator Allocation**:
   - Conflict-free exam scheduling, subject-interleaved row/column seating plans with capacity verification, and fair invigilator duty assignment.
4. **Attendance, Resource Booking, Announcements, ICS Calendar Export & Support**:
   - Timetable-integrated attendance (cancelled classes never counted as absences), double-booking-safe resource reservations, audience-targeted announcements, RFC-5545 `.ics` calendar export, and support tickets.
5. **React Frontend Expansion**:
   - Unified Campus Management hub (`/app/campus`) integrated into `AppLayout.tsx` and `App.tsx`.
