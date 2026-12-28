# UniOptima AI — Phase 2 Implementation Plan
## Professional Product Design and Frontend Transformation

**Branch:** `feature/phase-2-product-design` (branched from `feature/production-foundation`)  
**Tagline:** *Intelligent Scheduling. Smarter Campuses.*

---

## 1. Repository & Phase 1 Audit Summary
- **Backend (`/api` + `/api/v1`)**: FastAPI with 18 SQLAlchemy 2.0 ORM tables, Alembic migration `0001_initial_schema`, Argon2id + JWT auth (`/api/v1/auth/*`), RBAC (`admin`, `faculty`, `student`), persistent timetables + lifecycle + version control (`/api/v1/timetables/*`), async optimization jobs (`/api/v1/jobs/*`), validated CSV/Excel imports (`/api/v1/imports/*`), secured AI assistant (`/api/v1/assistant/*`), and legacy Greedy/GA/Analytics/Export endpoints (`/api/*`).
- **Verified Baseline**: 18/18 backend tests pass (`unit`, `integration`, `test_phase1_production_foundation.py`).
- **Legacy Frontend (`frontend/`)**: Preserved intact until the new React SPA reaches full functional parity.

---

## 2. Modern Frontend Architecture (`frontend-app/`)
- **Stack**: React 18, TypeScript, Vite, Tailwind CSS, Lucide React, React Router v6, TanStack Query v5, React Hook Form + Zod, Recharts, Framer Motion, Vitest + React Testing Library.
- **Structure**:
  - `src/types/` — Strongly typed API models for Auth, Timetables, Courses, Faculty, Classrooms, Cohorts, Analytics, Jobs, AI Assistant.
  - `src/services/` — Centralized typed HTTP client (`apiClient.ts`) with JWT Bearer injection, automatic 401 session-expiration handling, and domain service modules.
  - `src/context/` — `AuthContext` (JWT session, role-based helpers) & `ThemeContext` (Light/Dark mode with `localStorage` + `prefers-color-scheme`).
  - `src/components/ui/` — Reusable SaaS Design System (`Button`, `Card`, `Input`, `Badge`, `Modal`, `Table`, `Alert`, `Skeleton`, `EmptyState`).
  - `src/layouts/AppLayout.tsx` — Collapsible sidebar (role-scoped), top navbar, breadcrumbs, semester selector, theme toggle, user profile menu, mobile drawer.
  - `src/pages/` — Public Landing Page, Auth pages (Login, Forgot/Reset Password), Admin/Faculty/Student Dashboards, Smart Timetable Calendar, Academic Management, Optimization Studio, Analytics Dashboard, AI Assistant, Timetable History & Approval, Notifications & Settings.

---

## 3. Execution Milestones
1. Branch, plan & scaffold React/TypeScript/Vite/Tailwind app.
2. Design system (`components/ui/*`), `ThemeContext`, `AuthContext`, and typed API client.
3. Public Landing Page + Auth pages (Login, Forgot Password, Reset Password).
4. Application Shell (`AppLayout`) + Admin, Faculty, and Student Dashboards.
5. Smart Timetable interactive calendar + Academic Management CRUD & CSV/Excel import.
6. Optimization Studio + Analytics Dashboard (Recharts) + AI Assistant.
7. Timetable History & Approval Workflow + Notifications & Settings.
8. Production build (`npm run build`), Vitest suite, backend regression tests, Docker/FastAPI SPA integration, documentation, and Git commits.
