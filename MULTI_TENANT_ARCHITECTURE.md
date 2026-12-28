# Multi-Tenant SaaS Architecture — UniOptima AI (Phase 5)

## Tenant Isolation
- Every university-owned table (`campuses`, `academic_programs`, `courses`, `faculty`, `classrooms`, `timetables`, `exam_sessions`, `attendance_sessions`, `resource_bookings`, `announcements`, `subscriptions`, `support_tickets`, `knowledge_documents`, `audit_logs`) is scoped by `university_id`.
- Every protected `/api/v1/*` endpoint derives `university_id` exclusively from the authenticated JWT user record in PostgreSQL, never trusting frontend-supplied tenant IDs.

## Super Admin & Subscription Entitlements
- Platform-level `super_admin` role (`superadmin@unioptima.ai`) manages university onboarding and subscription tiers (`free`, `professional`, `enterprise`) via `/api/v1/campus/superadmin/*`.
- Feature entitlements (`exam_management`, `cp_sat`, `multi_agent_ai`, `what_if_simulator`, etc.) are enforced server-side via `has_entitlement(plan_code, feature)`.
