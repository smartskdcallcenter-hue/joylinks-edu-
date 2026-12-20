"""Password hashing shared by admin and student accounts."""
from __future__ import annotations

import hashlib
import hmac
import secrets

PBKDF2_ROUNDS = 600_000


def new_salt() -> str:
    return secrets.token_bytes(16).hex()


def hash_password(password: str, salt_hex: str) -> str:
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), PBKDF2_ROUNDS
    ).hex()


def verify_password(password: str, salt_hex: str, expected: str) -> bool:
    if not salt_hex or not expected:
        return False
    try:
        digest = hash_password(password, salt_hex)
    except ValueError:
        return False
    return hmac.compare_digest(digest, expected)
