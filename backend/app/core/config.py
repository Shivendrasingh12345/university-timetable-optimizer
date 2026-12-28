"""Centralized environment-based configuration for UniOptima AI."""

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent.parent.parent
DEFAULT_SQLITE_PATH = BASE_DIR / "data" / "unioptima.db"


class Settings:
    APP_NAME: str = os.getenv("APP_NAME", "UniOptima AI — University Timetable Optimizer")
    APP_ENV: str = os.getenv("APP_ENV", "development").lower()
    APP_VERSION: str = os.getenv("APP_VERSION", "3.0.0")
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO").upper()

    # Database: PostgreSQL in production/Docker (postgresql+psycopg://...), SQLite fallback locally
    DATABASE_URL: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{DEFAULT_SQLITE_PATH.as_posix()}",
    )

    # JWT & Auth
    JWT_SECRET_KEY: str = os.getenv("JWT_SECRET_KEY", "") or secrets.token_urlsafe(48)
    JWT_ALGORITHM: str = os.getenv("JWT_ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60"))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", "7"))

    # Rate Limiting (Auth endpoints)
    AUTH_RATE_LIMIT_MAX: int = int(os.getenv("AUTH_RATE_LIMIT_MAX", "20"))
    AUTH_RATE_LIMIT_WINDOW_SEC: int = int(os.getenv("AUTH_RATE_LIMIT_WINDOW_SEC", "60"))

    # Default seed admin credentials (override in production via env vars)
    DEFAULT_ADMIN_EMAIL: str = os.getenv("DEFAULT_ADMIN_EMAIL", "admin@galgotias.edu.in")
    DEFAULT_ADMIN_PASSWORD: str = os.getenv("DEFAULT_ADMIN_PASSWORD", "Admin@UniOptima2026!")


settings = Settings()
