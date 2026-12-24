import time

from types import SimpleNamespace
from uuid import uuid4

import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import snapshots
from app.api.auth import get_auth_context
from app.database.session import get_db


@pytest.fixture
def lab(monkeypatch):
    engagement_id = str(uuid4())
    snapshot_id = str(uuid4())
    digest = "a" * 64

    user = SimpleNamespace(
        id=str(uuid4()),
        role="pentester",
    )

    engagement = SimpleNamespace(
        id=engagement_id,
        lead_pentester_id=user.id,
        environment="lab",
        modules=["web"],
        expires_at=int(time.time()) + 3600,
        status="awaiting_approval",
        scope_digest=digest,
        scope_policy={},
    )

    calls = []

    class TestSession:
        def get(self, model, identifier):
            if identifier == engagement_id:
                return engagement
            return None

        def rollback(self):
            pass

    db = TestSession()

    monkeypatch.setattr(
        snapshots,
        "current_scope_approval",
        lambda db, engagement: object(),
    )

    monkeypatch.setattr(
        snapshots,
        "digest_scope",
        lambda policy: digest,
    )

    def stage(identifier):
        calls.append("stage")
        assert identifier == engagement_id

        return {"snapshot_id": snapshot_id}

    def register(engagement_id, payload, db, user):
        calls.append("register")

        assert str(payload.snapshotId) == snapshot_id
        assert payload.expectedScopeDigest == digest

        return {"data": {"id": snapshot_id}}

    monkeypatch.setattr(
        snapshots, "stage_snapshot", stage
    )

    monkeypatch.setattr(
        snapshots, "register_snapshot", register
    )

    app = FastAPI()
    app.include_router(snapshots.router)

    app.dependency_overrides[get_db] = lambda: db

    app.dependency_overrides[get_auth_context] = (
        lambda: (None, user)
    )

    with TestClient(app) as client:
        yield SimpleNamespace(
            client=client,
            user=user,
            engagement=engagement,
            calls=calls,
            digest=digest,
            url=(
                f"/api/v1/engagements/{engagement_id}"
                "/source-snapshots/stage"
            ),
        )


def submit(lab, **changes):
    payload = {"expectedScopeDigest": lab.digest}
    payload.update(changes)

    return lab.client.post(lab.url, json=payload)


def test_authorized_staging(lab):
    assert submit(lab).status_code == 201
    assert lab.calls == ["stage", "register"]


@pytest.mark.parametrize(
    "role",
    ["developer", "approver", "administrator"],
)
def test_unauthorized_role(lab, role):
    lab.user.role = role

    assert submit(lab).status_code == 403
    assert lab.calls == []


def test_unassigned_pentester(lab):
    lab.engagement.lead_pentester_id = str(uuid4())

    assert submit(lab).status_code == 404
    assert lab.calls == []


def test_stale_scope(lab):
    assert submit(
        lab, expectedScopeDigest="b" * 64
    ).status_code == 409

    assert lab.calls == []


def test_expired_scope(lab):
    lab.engagement.expires_at = 1

    assert submit(lab).status_code == 409
    assert lab.calls == []


def test_arbitrary_repository_path_rejected(lab):
    assert submit(
        lab, repository="/tmp/unapproved"
    ).status_code == 422

    assert lab.calls == []


def test_missing_approval(lab, monkeypatch):
    monkeypatch.setattr(
        snapshots,
        "current_scope_approval",
        lambda db, engagement: None,
    )

    assert submit(lab).status_code == 409
    assert lab.calls == []


def test_non_lab_environment(lab):
    lab.engagement.environment = "production"

    assert submit(lab).status_code == 409
    assert lab.calls == []
