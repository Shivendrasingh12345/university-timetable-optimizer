"""Authentication and account management routes (/api/v1/auth)."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.app.core.config import settings
from backend.app.database.session import get_db
from backend.app.models.db_models import Role, University, User
from backend.app.security.auth import (
    bearer_scheme,
    check_rate_limit,
    consume_password_reset_token,
    create_access_token,
    create_password_reset_token,
    create_refresh_token,
    decode_token,
    get_current_user,
    get_user_role_name,
    hash_password,
    record_audit_log,
    revoke_token,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


class RegisterRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)
    full_name: str = Field(..., min_length=2, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    role: str = Field(default="student", description="Only 'student' or 'faculty' allowed for public registration.")
    university_code: str = Field(default="GU")
    faculty_code: Optional[str] = None
    cohort_code: Optional[str] = None


class LoginRequest(BaseModel):
    email: str
    password: str


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=128)


class PasswordResetRequestBody(BaseModel):
    email: str


class PasswordResetConfirmBody(BaseModel):
    token: str
    new_password: str = Field(..., min_length=8, max_length=128)


def _user_profile(user: User, role_name: str) -> dict:
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": role_name,
        "university_id": user.university_id,
        "faculty_code": user.faculty_code,
        "cohort_code": user.cohort_code,
        "is_active": user.is_active,
        "created_at": user.created_at.isoformat() if user.created_at else None,
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)):
    """Register a new student or faculty account. Public admin registration is strictly forbidden."""
    check_rate_limit(request, action="register")
    requested_role = payload.role.strip().lower()
    if requested_role == "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Public registration cannot grant administrator privileges.",
        )
    if requested_role not in ("student", "faculty"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid role. Allowed public roles: 'student', 'faculty'.",
        )

    email = payload.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    uni = db.query(University).filter(University.code == payload.university_code).first()
    if not uni:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="University not found.")

    role = db.query(Role).filter(Role.name == requested_role).first()
    if not role:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Role table not seeded.")

    user = User(
        university_id=uni.id,
        role_id=role.id,
        email=email,
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        faculty_code=payload.faculty_code if requested_role == "faculty" else None,
        cohort_code=payload.cohort_code if requested_role == "student" else None,
        is_active=True,
    )
    db.add(user)
    db.flush()
    record_audit_log(
        db,
        action="auth.register",
        entity_type="user",
        entity_id=str(user.id),
        user=user,
        details={"role": requested_role},
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    db.refresh(user)
    return {"message": "Account registered successfully.", "user": _user_profile(user, requested_role)}


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    """Authenticate user with email and password, returning JWT access and refresh tokens."""
    check_rate_limit(request, action="login")
    email = payload.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    role_name = get_user_role_name(user, db)
    access_token = create_access_token(user, role_name)
    refresh_token = create_refresh_token(user, role_name)

    record_audit_log(
        db,
        action="auth.login",
        entity_type="user",
        entity_id=str(user.id),
        user=user,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        "user": _user_profile(user, role_name),
    }


@router.post("/refresh")
def refresh_tokens(payload: RefreshRequest, db: Session = Depends(get_db)):
    """Exchange a valid refresh token for a fresh access/refresh token pair."""
    decoded = decode_token(payload.refresh_token, expected_type="refresh")
    user_id = int(decoded["sub"])
    user = db.query(User).filter(User.id == user_id, User.is_active == True).first()  # noqa: E712
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found or inactive.")

    revoke_token(payload.refresh_token)
    role_name = get_user_role_name(user, db)
    return {
        "access_token": create_access_token(user, role_name),
        "refresh_token": create_refresh_token(user, role_name),
        "token_type": "bearer",
        "expires_in": settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
    }


@router.post("/logout")
def logout(
    payload: Optional[LogoutRequest] = None,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Revoke current access token (and optional refresh token)."""
    if credentials and credentials.credentials:
        revoke_token(credentials.credentials)
    if payload and payload.refresh_token:
        revoke_token(payload.refresh_token)
    record_audit_log(db, action="auth.logout", entity_type="user", entity_id=str(user.id), user=user)
    db.commit()
    return {"message": "Logged out successfully."}


@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Return the currently authenticated user's profile."""
    role_name = get_user_role_name(user, db)
    return {"user": _user_profile(user, role_name)}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Change password for the currently authenticated user."""
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password is incorrect.")
    user.password_hash = hash_password(payload.new_password)
    record_audit_log(db, action="auth.change_password", entity_type="user", entity_id=str(user.id), user=user)
    db.commit()
    return {"message": "Password updated successfully."}


@router.post("/password-reset/request")
def request_password_reset(
    payload: PasswordResetRequestBody,
    request: Request,
    db: Session = Depends(get_db),
):
    """Initiate a password reset workflow. Returns generic message to prevent email enumeration."""
    check_rate_limit(request, action="password_reset")
    user = db.query(User).filter(User.email == payload.email.strip().lower(), User.is_active == True).first()  # noqa: E712
    resp = {"message": "If an account exists for that email, a password reset token has been generated."}
    if user:
        token = create_password_reset_token(user.id)
        record_audit_log(db, action="auth.password_reset_requested", entity_type="user", entity_id=str(user.id), user=user)
        db.commit()
        if settings.APP_ENV != "production":
            resp["reset_token"] = token
    return resp


@router.post("/password-reset/confirm")
def confirm_password_reset(payload: PasswordResetConfirmBody, db: Session = Depends(get_db)):
    """Complete a password reset using a valid single-use reset token."""
    user_id = consume_password_reset_token(payload.token)
    if not user_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or expired reset token.")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    user.password_hash = hash_password(payload.new_password)
    record_audit_log(db, action="auth.password_reset_completed", entity_type="user", entity_id=str(user.id), user=user)
    db.commit()
    return {"message": "Password has been reset successfully."}
