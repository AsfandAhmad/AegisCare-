"""Cryptographic helpers: password hashing (hashlib) and reversible encryption (Fernet)."""

import hashlib
import hmac
import os
import secrets
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken

from . import config


# ---------------------------------------------------------------------------
# Password hashing
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Return a salted PBKDF2-SHA256 hash in the form 'pbkdf2_sha256$iter$salt$hash'."""
    salt = secrets.token_bytes(config.SALT_BYTES)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, config.PBKDF2_ITERATIONS
    )
    return f"pbkdf2_sha256${config.PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time check of a password against a stored hash."""
    try:
        algorithm, iterations, salt_hex, hash_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
        return hmac.compare_digest(digest.hex(), hash_hex)
    except (ValueError, AttributeError):
        return False


def sha256_hex(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------
# Fernet encryption (reversible protection of personal data at rest)
# ---------------------------------------------------------------------------

def _load_or_create_key() -> bytes:
    env_key = os.getenv(config.FERNET_KEY_ENV)
    if env_key:
        return env_key.encode("utf-8")

    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    if config.KEY_PATH.exists():
        return config.KEY_PATH.read_bytes().strip()

    key = Fernet.generate_key()
    # Create the key file readable by the owner only.
    fd = os.open(config.KEY_PATH, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as fh:
        fh.write(key)
    return key


@lru_cache(maxsize=1)
def get_fernet() -> Fernet:
    return Fernet(_load_or_create_key())


def encrypt(plaintext: str | None) -> str | None:
    if plaintext is None:
        return None
    return get_fernet().encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt(token: str | None) -> str | None:
    """Decrypt a Fernet token. Returns a placeholder if the token is invalid."""
    if token is None:
        return None
    try:
        return get_fernet().decrypt(token.encode("utf-8")).decode("utf-8")
    except (InvalidToken, ValueError):
        return "[DECRYPTION FAILED]"
