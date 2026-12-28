# Security Architecture — UniOptima AI

## Implemented Controls
1. **Password Security**: Argon2id hashing (`argon2-cffi`, `time_cost=2`, `memory_cost=65536`, `parallelism=2`). Plaintext passwords are never stored or logged.
2. **JWT Authentication**: Signed HS256 access tokens (60 min) and refresh tokens (7 days) with unique `jti` claims, strict token-type verification, refresh token rotation, and logout revocation.
3. **Server-Side RBAC**: Roles (`admin`, `faculty`, `student`) are always resolved from the database via `get_current_user()` and `require_roles(...)`. Frontend-supplied roles are never trusted. Public `/api/v1/auth/register` explicitly rejects `role="admin"` with HTTP `403`.
4. **Multi-Tenant & Cross-User Isolation**: Every `/api/v1/*` query filters by `user.university_id`. Students can only access `published` timetables; faculty can only edit their own availability.
5. **Rate Limiting**: Sliding-window rate limiter protects `/login`, `/register`, and `/password-reset/request` against brute-force attacks (HTTP `429`).
6. **SQL Injection Prevention**: All database queries use parameterized SQLAlchemy ORM expressions.
7. **Malicious Upload Protection**: CSV/Excel imports enforce file extension checks (`.csv`/`.xlsx` only), a 5 MB size cap, and strict schema validation before database writes.
8. **AI Assistant Hardening**: `/api/v1/assistant/chat` and `/confirm` require JWT authentication, block prompt-injection and SQL-like patterns, scope data by role, require `admin` role + hard-constraint validation for any schedule change, and write immutable `audit_logs`.
9. **Secret Management**: All secrets (`DATABASE_URL`, `JWT_SECRET_KEY`, API keys) are loaded from environment variables (`.env` is gitignored; `.env.example` contains placeholders only).
