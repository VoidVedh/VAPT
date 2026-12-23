import hashlib
import json

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement, ScopeApproval
from app.models.source_snapshot import SourceSnapshot
from app.models.user import User
from app.services import snapshot_storage as storage

if __package__:
    from .test_scope_approval import lab, decide, revise
    from .test_source_snapshot import repository
else:
    from test_scope_approval import lab, decide, revise
    from test_source_snapshot import repository


@pytest.fixture
def staged(lab, repository, tmp_path, monkeypatch):
    root = tmp_path.resolve() / "test-data"
    root.mkdir(mode=0o700)

    monkeypatch.setattr(storage, "DATA_ROOT", root)
    monkeypatch.setattr(storage, "INTAKE", root / "source-intake")
    monkeypatch.setattr(storage, "STORE", root / "source-snapshots")

    engagement = lab["engagement_id"]

    directory = storage.INTAKE / engagement
    directory.mkdir(mode=0o700, parents=True)

    repository.rename(directory / "repository")

    data = storage.stage_snapshot(engagement)
    sid = data["snapshot_id"]

    return {
        "url": f"/api/v1/engagements/{engagement}/source-snapshots",
        "payload": {
            "snapshotId": sid,
            "expectedScopeDigest": lab["digest"],
        },
        "archive": storage.STORE / f"{sid}.tar",
        "manifest": storage.STORE / f"{sid}.json",
        "data": data,
    }


def register(lab, staged, actor="pentester", **fields):
    headers = {"X-Test-Actor": actor} if actor else {}

    return lab["client"].post(
        staged["url"],
        headers=headers,
        json={**staged["payload"], **fields},
    )


def registration_counts(lab):
    with Session(lab["engine"]) as db:
        snapshots = db.scalars(
            select(SourceSnapshot.id)
        ).all()

        logs = db.scalars(
            select(AuditEvent.id).where(
                AuditEvent.event_type == "source_snapshot.registered"
            )
        ).all()

        return len(snapshots), len(logs)


def test_register_list_and_audit(lab, staged):
    response = register(lab, staged)

    assert response.status_code == 201, response.text

    item = response.json()["data"]
    meta = staged["data"]

    digest = hashlib.sha256(
        staged["archive"].read_bytes()
    ).hexdigest()

    assert item["id"] == meta["snapshot_id"]
    assert item["gitCommit"] == meta["git_commit"]
    assert item["archiveSha256"] == digest
    assert item["archiveSizeBytes"] == staged["archive"].stat().st_size
    assert item["createdById"] == lab["users"]["pentester"]
    assert item["engagementId"] == lab["engagement_id"]

    assert registration_counts(lab) == (1, 1)

    result = lab["client"].get(
        staged["url"],
        headers={"X-Test-Actor": "approver"},
    )

    assert result.status_code == 200
    assert result.json()["data"] == [item]
    assert str(storage.STORE) not in result.text

    with Session(lab["engine"]) as db:
        log = db.scalars(
            select(AuditEvent).where(
                AuditEvent.event_type == "source_snapshot.registered"
            )
        ).one()

        assert log.actor_id == lab["users"]["pentester"]
        assert log.scope_digest == lab["digest"]
        assert log.details["snapshotId"] == item["id"]
        assert log.details["archiveSha256"] == digest

        approval = db.get(
            ScopeApproval,
            lab["approval_id"],
        )

        assert approval.status == "pending"

        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        assert engagement.status == "awaiting_approval"


@pytest.mark.parametrize(
    "actor, expected",
    [
        (None, 401),
        ("admin", 403),
        ("developer", 403),
        ("approver", 403),
    ],
)
def test_registration_permissions(lab, staged, actor, expected):
    response = register(lab, staged, actor)

    assert response.status_code == expected
    assert registration_counts(lab) == (0, 0)


def test_unassigned_user_cannot_list(lab, staged):
    assert register(lab, staged).status_code == 201

    response = lab["client"].get(
        staged["url"],
        headers={"X-Test-Actor": "other_approver"},
    )

    assert response.status_code == 404


def test_duplicate_registration_is_one_event(lab, staged):
    assert register(lab, staged).status_code == 201
    assert register(lab, staged).status_code == 409

    assert registration_counts(lab) == (1, 1)


def test_same_size_archive_tampering(lab, staged):
    data = bytearray(staged["archive"].read_bytes())

    data[len(data) // 2] ^= 1

    staged["archive"].write_bytes(data)

    assert register(lab, staged).status_code == 409
    assert registration_counts(lab) == (0, 0)


def test_missing_archive(lab, staged):
    staged["archive"].unlink()

    assert register(lab, staged).status_code == 404
    assert registration_counts(lab) == (0, 0)


def test_snapshot_from_different_engagement(lab, staged):
    users = lab["users"]

    tomorrow = (
        datetime.now(timezone.utc).date()
        + timedelta(days=1)
    )

    response = lab["client"].post(
        "/api/v1/engagements",
        headers={"X-Test-Actor": "pentester"},
        json={
            "name": "Second Snapshot Lab",
            "application": "Second Test Application",
            "organization": "Test Organization",
            "stack": "PHP",
            "environment": "lab",
            "modules": ["web"],
            "leadPentester": users["pentester"],
            "ownerDeveloper": users["developer"],
            "approver": users["approver"],
            "allowedOriginsText": "http://127.0.0.1:3000",
            "androidPackageId": "",
            "approvalReference": "SNAPSHOT-TEST-002",
            "expiresAt": tomorrow.isoformat(),
            "allowCrossOriginRedirects": False,
        },
    )

    assert response.status_code == 201, response.text

    other = response.json()["data"]

    result = lab["client"].post(
        f"/api/v1/engagements/{other['id']}/source-snapshots",
        headers={"X-Test-Actor": "pentester"},
        json={
            **staged["payload"],
            "expectedScopeDigest": other["scopeDigest"],
        },
    )

    assert result.status_code == 404
    assert registration_counts(lab) == (0, 0)


def test_different_pentester_cannot_register(lab, staged):
    other_id = str(uuid4())

    with Session(lab["engine"]) as db:
        db.add(User(
            id=other_id,
            name="Other Pentester",
            email="otherlead@example.com",
            password_hash="test-only-unused",
            role="pentester",
            team="Test Lab",
            status="active",
        ))

        db.commit()

    lab["users"]["otherlead"] = other_id

    assert register(
        lab,
        staged,
        actor="otherlead",
    ).status_code == 404

    assert registration_counts(lab) == (0, 0)


def test_bad_engagement_id_type_fails_cleanly(lab, staged):
    data = dict(
        staged["data"],
        engagement_id=123,
    )

    staged["manifest"].write_text(
        json.dumps(data),
        encoding="utf-8",
    )

    assert register(lab, staged).status_code == 409
    assert registration_counts(lab) == (0, 0)


def test_stale_registration_after_scope_change(lab, staged):
    assert revise(lab).status_code == 200

    assert register(lab, staged).status_code == 409
    assert registration_counts(lab) == (0, 0)


def test_reject_client_supplied_path(lab, staged):
    response = register(
        lab,
        staged,
        repositoryPath="unused",
    )

    assert response.status_code == 422
    assert registration_counts(lab) == (0, 0)


def test_approved_scope_not_silently_extended(lab, staged):
    assert decide(lab, "approver").status_code == 200

    with Session(lab["engine"]) as db:
        before = db.get(
            Engagement,
            lab["engagement_id"],
        ).scope_policy

    assert register(lab, staged).status_code == 201

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        assert engagement.scope_policy == before
        assert engagement.scope_digest == lab["digest"]

        assert (
            staged["data"]["snapshot_id"]
            not in json.dumps(engagement.scope_policy)
        )


def test_audit_failure_rolls_back_snapshot_insert(lab, staged):
    def fail_after_flush(session, context):
        if session.get_bind() is not lab["engine"]:
            return

        if any(
            isinstance(obj, AuditEvent)
            for obj in session.new
        ):
            raise RuntimeError(
                "Simulated snapshot audit failure"
            )

    event.listen(Session, "after_flush", fail_after_flush)

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated snapshot audit failure",
        ):
            register(lab, staged)

    finally:
        event.remove(
            Session,
            "after_flush",
            fail_after_flush,
        )

    assert registration_counts(lab) == (0, 0)

    assert register(lab, staged).status_code == 201
    assert registration_counts(lab) == (1, 1)
