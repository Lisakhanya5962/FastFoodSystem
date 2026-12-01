
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import current_app


def generate_reset_token():
    """Generate a secure random token and its SHA-256 hash."""

    token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()

    return token, token_hash


def hash_reset_token(token):
    """Hash a supplied reset token for database comparison."""

    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def reset_token_expiry():
    """Return the token expiry time."""

    max_age = current_app.config.get(
        "PASSWORD_RESET_TOKEN_MAX_AGE",
        1800
    )

    return datetime.now(timezone.utc) + timedelta(seconds=max_age)


def is_reset_token_expired(expiry):
    """Check whether a reset token has expired."""

    if expiry is None:
        return True

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    return datetime.now(timezone.utc) >= expiry
