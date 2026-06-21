"""
Security helpers: salted password hashing using the standard library only
(PBKDF2-HMAC-SHA256) so the app has zero extra crypto dependencies.
"""
from __future__ import annotations

import hashlib
import hmac
import os

_ITERATIONS = 200_000
_ALGO = "sha256"


def hash_password(password: str) -> str:
    """Return a salted hash encoded as ``algo$iterations$salt$hash``."""
    if not password:
        raise ValueError("Password must not be empty")
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac(_ALGO, password.encode("utf-8"), salt, _ITERATIONS)
    return f"{_ALGO}${_ITERATIONS}${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored: str) -> bool:
    """Constant-time verification of *password* against a stored hash."""
    try:
        algo, iters, salt_hex, hash_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac(
            algo, password.encode("utf-8"), bytes.fromhex(salt_hex), int(iters)
        )
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False
