import hashlib
import json

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.engagement import Engagement, ScopeApproval
from app.models.audit_event import AuditEvent

if __package__:
    from .test_snapshot_registration import (
        lab, repository, staged, register, decide, revise, storage
    )
else:
    from test_snapshot_registration import (
        lab, repository, staged, register, decide, revise, storage
    )


def bind_snapshot(lab, staged):
    response = register(lab, staged)
    assert response.status_code == 201, response.text

    response = revise(
        lab,
        sourceSnapshotId=staged["data"]["snapshot_id"],
    )

    assert response.status_code == 200, response.text
    return response.json()["data"]


def select_current_approval(lab):
    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        approval = db.scalars(
            select(ScopeApproval).where(
                ScopeApproval.engagement_id == engagement.id,
                ScopeApproval.scope_digest == engagement.scope_digest,
                ScopeApproval.status == "pending",
            )
        ).one()

        lab["digest"] = engagement.scope_digest
        lab["approval_id"] = approval.id


def tamper_archive(staged):
    content = bytearray(staged["archive"].read_bytes())
    content[len(content) // 2] ^= 1
    staged["archive"].write_bytes(content)


def test_snapshot_identity_bound_to_scope(lab, staged):
    original_digest = lab["digest"]

    result = bind_snapshot(lab, staged)
    binding = result["scopePolicy"]["sourceSnapshot"]

    assert result["scopeDigest"] != original_digest
    assert result["authorizationStatus"] == "pending_approval"

    assert binding == {
        "id": staged["data"]["snapshot_id"],
        "gitCommit": staged["data"]["git_commit"],
        "archiveSha256": staged["data"]["archive_sha256"],
        "archiveSizeBytes": staged["data"]["archive_size_bytes"],
    }


def test_binding_invalidates_previous_approval(lab, staged):
    assert decide(lab, "approver").status_code == 200

    old_approval = lab["approval_id"]

    bind_snapshot(lab, staged)

    with Session(lab["engine"]) as db:
        assert db.get(
            ScopeApproval,
            old_approval,
        ).status == "invalidated"

    assert decide(lab, "approver").status_code == 409


def test_bound_snapshot_can_be_approved(lab, staged):
    bind_snapshot(lab, staged)
    select_current_approval(lab)

    response = decide(lab, "approver")

    assert response.status_code == 200, response.text
    assert response.json()["data"]["status"] == "approved"


def test_unregistered_snapshot_rejected(lab):
    response = revise(
        lab,
        sourceSnapshotId=str(uuid4()),
    )

    assert response.status_code == 404

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        assert engagement.scope_digest == lab["digest"]


def test_tampering_before_binding_rejected(lab, staged):
    assert register(lab, staged).status_code == 201

    tamper_archive(staged)

    response = revise(
        lab,
        sourceSnapshotId=staged["data"]["snapshot_id"],
    )

    assert response.status_code == 409


def test_tampering_after_binding_rejected(lab, staged):
    bind_snapshot(lab, staged)
    select_current_approval(lab)

    tamper_archive(staged)

    response = decide(lab, "approver")

    assert response.status_code == 409

    with Session(lab["engine"]) as db:
        assert db.get(
            ScopeApproval,
            lab["approval_id"],
        ).status == "pending"


def test_archive_and_manifest_replacement_rejected(lab, staged):
    assert register(lab, staged).status_code == 201

    tamper_archive(staged)

    metadata = dict(staged["data"])

    metadata["archive_sha256"] = hashlib.sha256(
        staged["archive"].read_bytes()
    ).hexdigest()

    staged["manifest"].write_text(
        json.dumps(metadata),
        encoding="utf-8",
    )

    verified = storage.verify_staged_snapshot(
        staged["data"]["snapshot_id"]
    )

    assert verified["archive_sha256"] == metadata["archive_sha256"]

    response = revise(
        lab,
        sourceSnapshotId=staged["data"]["snapshot_id"],
    )

    assert response.status_code == 409


def test_normal_revision_preserves_binding(lab, staged):
    first = bind_snapshot(lab, staged)
    select_current_approval(lab)

    assert decide(lab, "approver").status_code == 200

    response = revise(lab)

    assert response.status_code == 200, response.text

    result = response.json()["data"]

    assert (
        result["scopePolicy"]["sourceSnapshot"]
        == first["scopePolicy"]["sourceSnapshot"]
    )

    assert result["scopeDigest"] != first["scopeDigest"]
    assert result["authorizationStatus"] == "pending_approval"


def test_removing_snapshot_requires_new_approval(lab, staged):
    bind_snapshot(lab, staged)
    select_current_approval(lab)

    assert decide(lab, "approver").status_code == 200

    response = revise(
        lab,
        sourceSnapshotId=None,
    )

    assert response.status_code == 200, response.text

    result = response.json()["data"]

    assert "sourceSnapshot" not in result["scopePolicy"]
    assert result["authorizationStatus"] == "pending_approval"


def test_cross_engagement_binding_rejected(lab, staged):
    assert register(lab, staged).status_code == 201

    users = lab["users"]

    response = lab["client"].post(
        "/api/v1/engagements",
        headers={"X-Test-Actor": "pentester"},
        json={
            "name": "Second Binding Lab",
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
            "approvalReference": "BINDING-TEST-002",
            "expiresAt": (
                datetime.now(timezone.utc).date()
                + timedelta(days=1)
            ).isoformat(),
            "allowCrossOriginRedirects": False,
        },
    )

    assert response.status_code == 201, response.text

    other = response.json()["data"]

    other_lab = dict(
        lab,
        engagement_id=other["id"],
        digest=other["scopeDigest"],
    )

    result = revise(
        other_lab,
        sourceSnapshotId=staged["data"]["snapshot_id"],
    )

    assert result.status_code == 404


def test_snapshot_binding_in_audit_history(lab, staged):
    result = bind_snapshot(lab, staged)
    select_current_approval(lab)

    assert decide(lab, "approver").status_code == 200

    with Session(lab["engine"]) as db:
        events = db.scalars(
            select(AuditEvent).where(
                AuditEvent.engagement_id == lab["engagement_id"],
                AuditEvent.event_type.in_([
                    "scope.revised",
                    "scope.approved",
                ]),
            )
        ).all()

        assert len(events) == 2

        for audit_event in events:
            assert (
                audit_event.details["sourceSnapshot"]
                == result["scopePolicy"]["sourceSnapshot"]
            )


@pytest.mark.parametrize(
    "actor",
    ["admin", "developer", "approver"],
)
def test_snapshot_binding_role_denied(lab, staged, actor):
    assert register(lab, staged).status_code == 201

    response = revise(
        lab,
        actor=actor,
        sourceSnapshotId=staged["data"]["snapshot_id"],
    )

    assert response.status_code == 403
