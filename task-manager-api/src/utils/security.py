"""Password hashing with transparent upgrade of legacy unsalted MD5 hashes."""
import hashlib
import hmac

from werkzeug.security import check_password_hash, generate_password_hash

MODERN_HASH_PREFIXES = ("scrypt:", "pbkdf2:")


def hash_password(raw_password):
    return generate_password_hash(raw_password)


def verify_password(stored_hash, raw_password):
    """Returns (is_valid, needs_rehash)."""
    if stored_hash and stored_hash.startswith(MODERN_HASH_PREFIXES):
        return check_password_hash(stored_hash, raw_password), False
    legacy_hash = hashlib.md5(raw_password.encode()).hexdigest()  # legacy format, verification only
    is_valid = hmac.compare_digest(stored_hash or "", legacy_hash)
    return is_valid, is_valid
