"""Environment-driven settings. Read only by the composition root (src/app.py) and the entry point."""
import os
import secrets

from dotenv import load_dotenv

load_dotenv()


def _bool(name, default=False):
    return os.environ.get(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


def _list(name, default):
    return [item.strip() for item in os.environ.get(name, default).split(",") if item.strip()]


class Settings:
    # Secrets never have a literal default: an ephemeral random key is generated for development.
    SECRET_KEY = os.environ.get("SECRET_KEY") or secrets.token_hex(32)

    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///tasks.db")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    DEBUG = _bool("FLASK_DEBUG", False)
    # Namespaced on purpose: generic HOST/PORT variables are often exported by shells/platforms and would
    # silently move the server away from the documented port 5000.
    HOST = os.environ.get("APP_HOST", "127.0.0.1")
    PORT = int(os.environ.get("APP_PORT", "5000"))

    # Comma-separated list of allowed origins. "*" keeps the original open behavior for local development;
    # set explicit origins in any shared environment.
    CORS_ORIGINS = _list("CORS_ORIGINS", "*")

    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO")
