from __future__ import annotations

import os
import secrets
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BASE_DIR.parent
FRONTEND_DIR = PROJECT_ROOT / "frontend"
SECRET_FILE = BASE_DIR / ".jwt_secret"


def _load_or_create_secret() -> str:
    env_secret = os.getenv("JWT_SECRET") or os.getenv("MONETRA_JWT_SECRET")
    if env_secret:
        return env_secret
    if SECRET_FILE.exists():
        stored = SECRET_FILE.read_text(encoding="utf-8").strip()
        if stored:
            return stored
    generated = secrets.token_urlsafe(48)
    SECRET_FILE.write_text(generated, encoding="utf-8")
    return generated


def _resolve_database_url() -> str:
    raw = (
        os.getenv("MONETRA_DATABASE_URL")
        or os.getenv("DATABASE_URL")
        or f"sqlite:///{(BASE_DIR / 'monetra.db').as_posix()}"
    ).strip()
    if raw.startswith("postgres://"):
        return "postgresql+psycopg://" + raw[len("postgres://"):]
    if raw.startswith("postgresql://"):
        return "postgresql+psycopg://" + raw[len("postgresql://"):]
    return raw


class Settings:
    APP_NAME: str = "Monetra API"
    APP_VERSION: str = "1.0.0"
    DATABASE_URL: str = _resolve_database_url()
    JWT_SECRET: str = _load_or_create_secret()
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_HOURS: int = int(os.getenv("MONETRA_TOKEN_HOURS", "168"))
    EXCHANGE_CACHE_TTL_SECONDS: int = 3600


settings = Settings()
