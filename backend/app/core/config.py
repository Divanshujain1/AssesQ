"""Environment configuration with safe offline defaults."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "AssessIQ")
    environment: str = os.getenv("ENVIRONMENT", "development")
    auth_dev_mode: bool = _bool("AUTH_DEV_MODE", False)
    jwt_secret: str = os.getenv("JWT_SECRET", os.getenv("SUPABASE_JWT_SECRET", "change-me-dev-only"))
    database_url: str = os.getenv("DATABASE_URL", "sqlite:///./assessiq.db")
    redis_url: str | None = os.getenv("REDIS_URL") or None
    storage_dir: str = os.getenv("ASSESSIQ_STORAGE_DIR", ".assessiq_storage")
    max_upload_bytes: int = int(os.getenv("MAX_UPLOAD_BYTES", str(20 * 1024 * 1024)))
    cors_origins: tuple[str, ...] = tuple(x.strip() for x in os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",") if x.strip())

    @property
    def production(self) -> bool:
        return self.environment.lower() in {"prod", "production", "staging"}


settings = Settings()
