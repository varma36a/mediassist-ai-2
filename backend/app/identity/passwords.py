"""Password hashing with Argon2, which is slow on purpose to make guessing expensive."""

import asyncio

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()

# Checked when the user does not exist, so both cases take about the same time.
_UNKNOWN_USER_HASH = _hasher.hash("no user has this password")


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def _verify(stored_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False


async def password_matches(stored_hash: str | None, password: str) -> bool:
    # Hashing keeps the CPU busy, so it runs in a thread and other requests can continue.
    correct = await asyncio.to_thread(_verify, stored_hash or _UNKNOWN_USER_HASH, password)
    return correct and stored_hash is not None
