"""Authentication, Argon2id password hashing, JWT tokens, RBAC, rate limiting, and audit logging."""
from __future__ import annotations

import secrets
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Any, Callable, Deque, Dict, Optional, Set

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.database.session import get_db
from backend.app.models.db_models import AuditLog, Role, User

# Argon2id password hasher (OWASP recommended parameters)
_ph = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)

# Revoked token JTIs (for logout / refresh rotation)
_REVOKED_JTIS: Set[str] = set()

# Password reset tokens: token -> {"user_id": int, "expires_at": float}
_PASSWORD_RESET_TOKENS: Dict[str, Dict[str, Any]] = {}

# Sliding-window rate limiter: key (ip:endpoint) -> deque of timestamps
_RATE_LIMIT_BUCKETS: Dict[str, Deque[float]] = defaultdict(deque)

bearer_scheme = HTTPBearer(auto_error=False)


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not password or len(password) < 8:
        raise ValueError("Password must be at least 8 characters long.")
    return _ph.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _ph.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def create_access_token(user: User, role_name: str) -> str:
    """Create a signed JWT access token."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "email": user.email,
        "role": role_name,
        "university_id": user.university_id,
        "faculty_code": user.faculty_code,
        "cohort_code": user.cohort_code,
        "type": "access",
        "jti": secrets.token_hex(16),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_refresh_token(user: User, role_name: str) -> str:
    """Create a signed JWT refresh token."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user.id),
        "role": role_name,
        "university_id": user.university_id,
        "type": "refresh",
        "jti": secrets.token_hex(16),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def decode_token(token: str, expected_type: str = "access") -> Dict[str, Any]:
    """Decode and validate a JWT token, checking signature, expiration, type, and revocation."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has expired. Please log in again.",
        )
    except jwt.InvalidTokenError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
        )

    if payload.get("type") != expected_type:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid token type. Expected '{expected_type}'.",
        )

    jti = payload.get("jti")
    if jti and jti in _REVOKED_JTIS:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked. Please log in again.",
        )

    return payload


def revoke_token(token: str) -> None:
    """Revoke a JWT token by its JTI."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"verify_exp": False},
        )
        jti = payload.get("jti")
        if jti:
            _REVOKED_JTIS.add(jti)
    except jwt.InvalidTokenError:
        pass


def check_rate_limit(request: Request, action: str = "auth") -> None:
    """Enforce sliding-window rate limiting on sensitive auth endpoints."""
    client_ip = request.client.host if request.client else "unknown"
    key = f"{client_ip}:{action}"
    now = time.monotonic()
    window = settings.AUTH_RATE_LIMIT_WINDOW_SEC
    max_attempts = settings.AUTH_RATE_LIMIT_MAX

    bucket = _RATE_LIMIT_BUCKETS[key]
    while bucket and (now - bucket[0]) > window:
        bucket.popleft()

    if len(bucket) >= max_attempts:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail=f"Too many {action} attempts. Please try again in {window} seconds.",
        )
    bucket.append(now)


def reset_rate_limits() -> None:
    """Clear rate limit buckets (used in tests)."""
    _RATE_LIMIT_BUCKETS.clear()


def create_password_reset_token(user_id: int, ttl_seconds: int = 900) -> str:
    """Generate a single-use password reset token valid for 15 minutes."""
    token = secrets.token_urlsafe(32)
    _PASSWORD_RESET_TOKENS[token] = {
        "user_id": user_id,
        "expires_at": time.time() + ttl_seconds,
    }
    return token


def consume_password_reset_token(token: str) -> Optional[int]:
    """Validate and consume a password reset token, returning user_id or None."""
    entry = _PASSWORD_RESET_TOKENS.pop(token, None)
    if not entry:
        return None
    if time.time() > entry["expires_at"]:
        return None
    return int(entry["user_id"])


def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """FastAPI dependency: authenticate Bearer JWT and load active user from DB."""
    if credentials is None or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    payload = decode_token(credentials.credentials, expected_type="access")
    user_id = int(payload["sub"])
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found or deactivated.",
        )
    return user


def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Optional[User]:
    """FastAPI dependency: return authenticated User if Bearer token is provided, else None."""
    if credentials is None or not credentials.credentials:
        return None
    payload = decode_token(credentials.credentials, expected_type="access")
    user_id = int(payload["sub"])
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()  # noqa: E712
    return user


def get_user_role_name(user: User, db: Session) -> str:
    """Resolve the authoritative role name for a user from the database."""
    if user.role is not None:
        return user.role.name
    role = db.query(Role).filter(Role.id == user.role_id).first()
    return role.name if role else "student"


def require_roles(*allowed_roles: str) -> Callable:
    """FastAPI dependency factory enforcing server-side role-based access control."""

    def _checker(
        user: User = Depends(get_current_user),
        db: Session = Depends(get_db),
    ) -> User:
        role_name = get_user_role_name(user, db)
        if role_name not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Insufficient permissions. Required role: {', '.join(allowed_roles)}.",
            )
        return user

    return _checker


def record_audit_log(
    db: Session,
    action: str,
    entity_type: str,
    entity_id: Optional[str] = None,
    user: Optional[User] = None,
    university_id: Optional[int] = None,
    details: Optional[Dict[str, Any]] = None,
    ip_address: Optional[str] = None,
) -> AuditLog:
    """Persist an immutable audit log entry."""
    payload = dict(details or {})
    if ip_address:
        payload["ip_address"] = ip_address
    entry = AuditLog(
        university_id=university_id or (user.university_id if user else 1),
        user_id=user.id if user else None,
        action=action,
        resource_type=entity_type,
        resource_id=str(entity_id) if entity_id is not None else None,
        details_json=payload,
    )
    db.add(entry)
    db.flush()
    return entry
