import pytest

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, update
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database.session import Base, get_db
from app.core.security import hash_password
from app.models.user import User
from app.models.auth_session import AuthSession

TEST_PASSWORD = "synthetic test passphrase only"


@pytest.fixture
def setup():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(engine)

    with Session(engine) as db:
        for role in ("administrator", "developer"):
            db.add(User(
                name=role,
                email=f"{role}@example.com",
                password_hash=hash_password(TEST_PASSWORD),
                role=role,
                team="Test",
                status="active",
            ))
        db.commit()

    def override_db():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_db

    try:
        with TestClient(app) as client:
            yield client, engine
    finally:
        app.dependency_overrides.pop(get_db, None)
        engine.dispose()


def sign_in(client, role="administrator"):
    response = client.post("/api/v1/auth/login", json={
        "email": f"{role}@example.com",
        "password": TEST_PASSWORD,
    })

    assert response.status_code == 200

    token = response.json()["data"]["accessToken"]

    return {"Authorization": f"Bearer {token}"}


def test_valid_login_and_logout(setup):
    client, _ = setup
    headers = sign_in(client)

    me = client.get("/api/v1/auth/me", headers=headers)

    assert me.status_code == 200
    assert me.json()["data"]["role"] == "administrator"
    assert "password_hash" not in me.json()["data"]

    assert client.post(
        "/api/v1/auth/logout", headers=headers
    ).status_code == 204

    assert client.get(
        "/api/v1/auth/me", headers=headers
    ).status_code == 401


def test_invalid_login(setup):
    client, _ = setup

    result = client.post("/api/v1/auth/login", json={
        "email": "administrator@example.com",
        "password": "incorrect",
    })

    assert result.status_code == 401


def test_missing_token(setup):
    client, _ = setup

    assert client.get("/api/v1/auth/me").status_code == 401


def test_developer_permission_denied(setup):
    client, _ = setup

    assert client.get(
        "/api/v1/users",
        headers=sign_in(client, "developer"),
    ).status_code == 403


def test_administrator_permission(setup):
    client, _ = setup

    result = client.get(
        "/api/v1/users",
        headers=sign_in(client),
    )

    assert result.status_code == 200
    assert "password_hash" not in result.text


def test_expired_session(setup):
    client, engine = setup
    headers = sign_in(client)

    with Session(engine) as db:
        db.execute(
            update(AuthSession).values(
                created_at=1,
                expires_at=2,
            )
        )
        db.commit()

    assert client.get(
        "/api/v1/auth/me", headers=headers
    ).status_code == 401
