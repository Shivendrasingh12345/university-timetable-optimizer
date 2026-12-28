# Frontend Architecture — UniOptima AI (Phase 2)

## Technology Stack (`frontend-app/`)
- **Framework**: React 18 + TypeScript 5 + Vite 6
- **Styling**: Tailwind CSS 3 (`darkMode: "class"`) + Inter font + WCAG 2.2 AA contrast & reduced-motion support
- **Routing**: React Router v6 with lazy-loaded route code-splitting (`React.lazy` + `Suspense`) and `ProtectedRoute` RBAC guards
- **Server State**: TanStack Query v5 with caching (`staleTime: 30s`) and automatic invalidation after mutations
- **Forms & Validation**: React Hook Form + Zod (`@hookform/resolvers`)
- **Charts & Motion**: Recharts (responsive bar charts) + Framer Motion
- **Icons**: Lucide React

## Directory Layout
- `src/types/api.ts`: Strongly typed interfaces for Auth, Timetables, Courses, Faculty, Classrooms, Cohorts, Jobs, Audit Logs, and AI Assistant.
- `src/services/apiClient.ts`: Centralized HTTP client with JWT Bearer injection, 401 session-expiration handling, and domain APIs (`authApi`, `academicApi`, `timetableApi`, `assistantApi`).
- `src/context/`: `AuthContext.tsx` (JWT session) and `ThemeContext.tsx` (Light/Dark theme).
- `src/components/ui/index.tsx`: Reusable SaaS design system primitives.
- `src/layouts/AppLayout.tsx`: Collapsible sidebar, top navbar, breadcrumbs, semester badge, theme toggle, user profile, mobile drawer.
- `src/pages/`: 13 lazy-loaded pages covering Landing, Auth, Admin/Faculty/Student Portals, Smart Timetable, Academic Management, Optimization Studio, Analytics, AI Assistant, Timetable History, Notifications, and Settings.

## Backward Compatibility
The original Vanilla HTML/CSS/JS frontend in `frontend/` remains intact at `/static/index.html`.
