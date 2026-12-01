import os
from datetime import timedelta
from dotenv import load_dotenv
from sqlalchemy.pool import NullPool

load_dotenv()


def normalize_database_url(url: str | None) -> str | None:
    """Normalize PostgreSQL URLs for SQLAlchemy 2.0 compatibility."""
    if not url:
        return None
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        cleaned = "postgresql://" + cleaned[len("postgres://") :]
    return cleaned


def is_vercel_environment() -> bool:
    """Return True when running inside Vercel serverless runtime."""
    return bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))


class Config:
    """Base configuration shared across all environments."""

    SECRET_KEY = os.environ.get("SECRET_KEY") or "dev-only-insecure-key-change-in-production"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    WTF_CSRF_ENABLED = True
    WTF_CSRF_TIME_LIMIT = 3600

    # Session & Cookie Security
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SAMESITE = "Lax"
    PERMANENT_SESSION_LIFETIME = timedelta(hours=12)

    # Optional Gemini API integration
    GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()

    # Optional Cloud File Storage (Cloudinary) for Vercel-compatible uploads
    CLOUDINARY_CLOUD_NAME = os.environ.get("CLOUDINARY_CLOUD_NAME", "").strip()
    CLOUDINARY_API_KEY = os.environ.get("CLOUDINARY_API_KEY", "").strip()
    CLOUDINARY_API_SECRET = os.environ.get("CLOUDINARY_API_SECRET", "").strip()
    MAX_CONTENT_LENGTH = 8 * 1024 * 1024  # 8 MB upload guard

    # Registration Authorization Codes for Teacher / Admin Self-Registration
    ADMIN_REGISTRATION_CODE = (
        os.environ.get("ADMIN_REGISTRATION_CODE") or "CAMPUS-ADMIN-2026"
    ).strip()
    TEACHER_REGISTRATION_CODE = (
        os.environ.get("TEACHER_REGISTRATION_CODE") or "CAMPUS-TEACHER-2026"
    ).strip()

    # Campus metadata defaults
    CAMPUS_NAME = "Smart Campus Institute of Technology"
    DEFAULT_DEPARTMENTS = [
        "Computer Science",
        "Information Technology",
        "Electronics & Communication",
        "Mechanical Engineering",
        "Civil Engineering",
        "Electrical Engineering",
        "Artificial Intelligence & Data Science",
    ]
    DAYS_OF_WEEK = [
        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
    ]
    NOTICE_CATEGORIES = [
        "Academic",
        "Examination",
        "Events",
        "Administration",
        "Scholarship",
        "Placement",
        "General",
    ]

    _raw_db_url = normalize_database_url(os.environ.get("DATABASE_URL"))
    DB_CONFIGURED = bool(_raw_db_url)
    SQLALCHEMY_DATABASE_URI = (
        _raw_db_url
        if _raw_db_url
        else "postgresql://unconfigured:unconfigured@localhost:5432/smart_campus"
    )

    IS_VERCEL = is_vercel_environment()
    SESSION_COOKIE_SECURE = IS_VERCEL or os.environ.get("FLASK_ENV") == "production"
    REMEMBER_COOKIE_SECURE = SESSION_COOKIE_SECURE

    if IS_VERCEL:
        SQLALCHEMY_ENGINE_OPTIONS = {
            "poolclass": NullPool,
            "pool_pre_ping": True,
            "connect_args": {"connect_timeout": 8},
        }
    else:
        SQLALCHEMY_ENGINE_OPTIONS = {
            "pool_pre_ping": True,
            "pool_recycle": 300,
            "pool_size": 5,
            "max_overflow": 10,
        }


class DevelopmentConfig(Config):
    """Local development configuration."""

    DEBUG = True
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False


class ProductionConfig(Config):
    """Production configuration (Vercel + Neon PostgreSQL)."""

    DEBUG = False
    SESSION_COOKIE_SECURE = True
    REMEMBER_COOKIE_SECURE = True


class TestingConfig(Config):
    """Isolated test configuration for automated test suites."""

    TESTING = True
    DEBUG = False
    WTF_CSRF_ENABLED = False
    DB_CONFIGURED = True
    SESSION_COOKIE_SECURE = False
    REMEMBER_COOKIE_SECURE = False
    SQLALCHEMY_DATABASE_URI = (
        normalize_database_url(os.environ.get("TEST_DATABASE_URL")) or "sqlite:///:memory:"
    )
    SQLALCHEMY_ENGINE_OPTIONS = {}


config_by_name = {
    "development": DevelopmentConfig,
    "production": ProductionConfig,
    "testing": TestingConfig,
}


def get_config_name() -> str:
    """Determine active configuration name from environment variables."""
    if os.environ.get("TESTING", "").lower() in {"1", "true", "yes"}:
        return "testing"
    if is_vercel_environment() or os.environ.get("FLASK_ENV") == "production":
        return "production"
    return "development"
