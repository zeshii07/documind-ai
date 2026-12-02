
import base64
import hashlib
import hmac
import secrets


# Password hashing configuration.
HASH_ALGORITHM = "sha256"
ITERATIONS = 600_000
SALT_LENGTH = 16


def hash_password(password: str) -> str:
    """
    Convert a plain-text password into a secure password hash.

    A random salt is generated for every password.
    The original password is never stored.
    """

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
    """
    Verify a plain-text password against its stored hash.

    Returns True if the password matches, otherwise False.
    """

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
