"""Password and token primitives: bcrypt (cost >= 12), SHA-256 token and address hashes."""

from __future__ import annotations

import hashlib
import secrets

import bcrypt

from app.config import get_settings

_MAX_BCRYPT_BYTES = 72
MIN_BCRYPT_ROUNDS = 12


def _prepare(password: str) -> bytes:
    return password.encode("utf-8")[:_MAX_BCRYPT_BYTES]


def hash_password(password: str, rounds: int | None = None) -> str:
    cost = max(rounds or get_settings().bcrypt_rounds, MIN_BCRYPT_ROUNDS)
    return bcrypt.hashpw(_prepare(password), bcrypt.gensalt(rounds=cost)).decode("ascii")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(_prepare(password), password_hash.encode("ascii"))
    except ValueError:
        return False


_DUMMY_HASH: str | None = None


def burn_password_check(password: str) -> None:
    """Constant-ish work for unknown accounts so timing does not reveal account existence."""
    global _DUMMY_HASH
    if _DUMMY_HASH is None:
        _DUMMY_HASH = hash_password("not-a-real-password")
    verify_password(password, _DUMMY_HASH)


def new_token() -> str:
    return secrets.token_urlsafe(32)


def sha256_hex(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def hash_token(token: str) -> str:
    return sha256_hex(token)
