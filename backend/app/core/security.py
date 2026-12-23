import hashlib
import secrets

from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerificationError


password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=32768,
    parallelism=1,
    type=Type.ID,
)


def hash_password(password: str) -> str:
    if not 15 <= len(password) <= 128:
        raise ValueError("Password must contain 15-128 characters.")

    return password_hasher.hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    if len(password) > 128:
        return False

    try:
        return password_hasher.verify(stored_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def generate_session_token() -> str:
    return secrets.token_urlsafe(32)


def hash_session_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
