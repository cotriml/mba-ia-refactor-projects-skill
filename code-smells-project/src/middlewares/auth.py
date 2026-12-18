"""Admin guard: requires the X-Admin-Token header to match ADMIN_TOKEN (fails closed when unset)."""
import hmac
from functools import wraps

from flask import current_app, request

from src.utils.errors import ForbiddenError

ADMIN_TOKEN_HEADER = "X-Admin-Token"


def require_admin(view):
    @wraps(view)
    def wrapper(*args, **kwargs):
        expected = current_app.config.get("ADMIN_TOKEN") or ""
        provided = request.headers.get(ADMIN_TOKEN_HEADER, "")
        if not expected or not hmac.compare_digest(provided.encode(), expected.encode()):
            raise ForbiddenError("Acesso restrito a administradores")
        return view(*args, **kwargs)
    return wrapper
