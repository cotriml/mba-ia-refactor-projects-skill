"""Application settings read from environment variables (never hardcode secrets here)."""
import os
import secrets
from dataclasses import dataclass, field

APP_VERSION = "1.0.0"
DEFAULT_PORT = 5000
DEFAULT_CORS_ORIGINS = "http://localhost:5000,http://127.0.0.1:5000"


def _env_bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _env_list(name, default):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    secret_key: str
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = DEFAULT_PORT
    database_path: str = "loja.db"
    cors_origins: list = field(default_factory=lambda: DEFAULT_CORS_ORIGINS.split(","))
    admin_token: str = ""
    seed_admin_password: str = ""
    environment: str = "producao"
    version: str = APP_VERSION


def load_settings():
    return Settings(
        # Ephemeral random key when not configured: sessions do not survive restarts, but no secret lives in code.
        secret_key=os.environ.get("SECRET_KEY") or secrets.token_hex(32),
        debug=_env_bool("FLASK_DEBUG", False),
        host=os.environ.get("APP_HOST", "127.0.0.1"),
        port=int(os.environ.get("APP_PORT", str(DEFAULT_PORT))),
        database_path=os.environ.get("DATABASE_PATH", "loja.db"),
        cors_origins=_env_list("CORS_ORIGINS", DEFAULT_CORS_ORIGINS),
        admin_token=os.environ.get("ADMIN_TOKEN", ""),
        seed_admin_password=os.environ.get("SEED_ADMIN_PASSWORD", ""),
        environment=os.environ.get("APP_ENV", "producao"),
    )
