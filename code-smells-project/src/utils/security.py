"""Password hashing helpers (werkzeug.security ships with Flask)."""
import hmac

from werkzeug.security import check_password_hash, generate_password_hash

MODERN_HASH_PREFIXES = ("scrypt:", "pbkdf2:")


def hash_password(raw_password):
    return generate_password_hash(raw_password)


def verify_password(stored_password, raw_password):
    """Return (is_valid, needs_rehash).

    Legacy rows created by the previous version store the password in plaintext; they are accepted once
    and flagged for an immediate re-hash so existing users keep working.
    """
    stored_password = stored_password or ""
    if stored_password.startswith(MODERN_HASH_PREFIXES):
        return check_password_hash(stored_password, raw_password), False
    is_valid = hmac.compare_digest(stored_password.encode(), raw_password.encode())
    return is_valid, is_valid
