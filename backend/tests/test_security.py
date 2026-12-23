import pytest

from app.core.security import (
    hash_password,
    verify_password,
    generate_session_token,
    hash_session_token,
)


def test_password_verification():
    password = "synthetic passphrase for testing"
    stored = hash_password(password)

    assert stored.startswith("$argon2id$")
    assert stored != password
    assert verify_password(password, stored)
    assert not verify_password("incorrect password", stored)


def test_weak_password_rejected():
    with pytest.raises(ValueError):
        hash_password("short")


def test_invalid_hash_rejected():
    assert not verify_password("example", "invalid-hash")


def test_random_sessions():
    first = generate_session_token()
    second = generate_session_token()

    assert first != second
    assert len(hash_session_token(first)) == 64
    assert first != hash_session_token(first)
