
import base64
import hashlib
import hmac
import secrets

from datetime import datetime, timedelta, timezone

import jwt
from jwt.exceptions import InvalidTokenError

from app.core.config import settings


# -----------------------------------------------
# PASSWORD SECURITY
# -----------------------------------------------

HASH_ALGORITHM = "sha256"
ITERATIONS = 600_000
SALT_LENGTH = 16


def hash_password(password: str) -> str:
    """Generate a salted PBKDF2 password hash."""

    if not password:
        raise ValueError("Password cannot be empty.")

    salt = secrets.token_bytes(SALT_LENGTH)

    password_hash = hashlib.pbkdf2_hmac(
        HASH_ALGORITHM,
        password.encode("utf-8"),
        salt,
        ITERATIONS
    )

    encoded_salt = base64.b64encode(salt).decode("utf-8")
    encoded_hash = base64.b64encode(password_hash).decode("utf-8")

    return (
        f"pbkdf2_{HASH_ALGORITHM}"
        f"${ITERATIONS}"
        f"${encoded_salt}"
        f"${encoded_hash}"
    )


def verify_password(
    plain_password: str,
    stored_hash: str
) -> bool:
    """Verify a password against its stored hash."""

    try:
        algorithm, iterations, encoded_salt, encoded_hash = (
            stored_hash.split("$")
        )

        if algorithm != "pbkdf2_sha256":
            return False

        salt = base64.b64decode(
            encoded_salt,
            validate=True
        )

        expected_hash = base64.b64decode(
            encoded_hash,
            validate=True
        )

        if len(salt) != SALT_LENGTH:
            return False

        iteration_count = int(iterations)

        if not 1 <= iteration_count <= 2_000_000:
            return False

        actual_hash = hashlib.pbkdf2_hmac(
            HASH_ALGORITHM,
            plain_password.encode("utf-8"),
            salt,
            iteration_count
        )

        return hmac.compare_digest(
            actual_hash,
            expected_hash
        )

    except (ValueError, TypeError, AttributeError):
        return False


# -----------------------------------------------
# JWT TOKEN GENERATION
# -----------------------------------------------

def create_access_token(
    subject: str | int,
    expires_delta: timedelta | None = None
) -> str:
    """
    Create a signed JWT access token.

    The subject identifies the authenticated user.
    """

    now = datetime.now(timezone.utc)

    if expires_delta is None:
        expires_delta = timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

    expiration = now + expires_delta

    payload = {
        "sub": str(subject),
        "iat": now,
        "exp": expiration
    }

    token = jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM
    )

    return token


# -----------------------------------------------
# JWT TOKEN VERIFICATION
# -----------------------------------------------

def verify_access_token(token: str) -> dict | None:
    """
    Verify JWT signature and expiration.

    Returns the token payload if valid.
    Returns None if invalid or expired.
    """

    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM]
        )

        subject = payload.get("sub")

        if not isinstance(subject, str) or not subject:
            return None

        return payload

    except InvalidTokenError:
        return None
