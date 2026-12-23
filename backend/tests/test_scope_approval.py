import time
from uuid import uuid4

import pytest

from fastapi import Depends, HTTPException, Request
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.main import app
from app.database.session import Base, get_db
from app.api.auth import get_auth_context
from app.api.engagements import digest_scope, iso_time
from app.models.user import User
from app.models.engagement import Engagement, ScopeApproval


@pytest.fixture
def lab():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    Base.metadata.create_all(engine)

    users = {}

    with Session(engine) as db:
        for name, role in [
            ("admin", "administrator"),
            ("pentester", "pentester"),
            ("developer", "developer"),
            ("approver", "approver"),
            ("other_approver", "approver"),
        ]:
            member = User(
                id=str(uuid4()),
                name=name,
                email=f"{name}@example.com",
                password_hash="test-only-unused",
                role=role,
                team="Test Lab",
                status="active",
            )

            db.add(member)
            users[name] = member.id

        db.flush()

        now = int(time.time())
        expires = now + 3600
        engagement_id = str(uuid4())

        policy = {
            "schemaVersion": 1,
            "engagementId": engagement_id,
            "environment": "lab",
            "modules": ["web"],
            "allowedOrigins": ["http://127.0.0.1:3000"],
            "excludedPaths": [],
            "allowedAssessmentModes": [
                "api_discovery",
                "source_sast",
                "sca_dependencies",
                "leak_detection",
            ],
            "allowCrossOriginRedirects": False,
            "androidPackageIds": [],
            "approvalReference": "TEST-AUTH-001",
            "expiresAt": iso_time(expires),
            "leadPentesterId": users["pentester"],
            "ownerDeveloperId": users["developer"],
            "approverId": users["approver"],
        }

        digest = digest_scope(policy)

        engagement = Engagement(
            id=engagement_id,
            name="Authorization Test Lab",
            application="Test Application",
            organization="Test Organization",
            stack="PHP",
            environment="lab",
            modules=["web"],
            lead_pentester_id=users["pentester"],
            owner_developer_id=users["developer"],
            approver_id=users["approver"],
            status="awaiting_approval",
            scope_policy=policy,
            scope_digest=digest,
            created_at=now,
            expires_at=expires,
        )

        db.add(engagement)
        db.flush()

        approval = ScopeApproval(
            engagement_id=engagement_id,
            requested_by_id=users["pentester"],
            approver_id=users["approver"],
            scope_digest=digest,
            status="pending",
            requested_at=now,
        )

        db.add(approval)
        db.flush()

        approval_id = approval.id
        db.commit()

    def test_db():
        with Session(engine) as db:
            yield db

    def test_auth(
        request: Request,
        db: Session = Depends(get_db),
    ):
        actor = request.headers.get("X-Test-Actor")
        user_id = users.get(actor)

        member = db.get(User, user_id) if user_id else None

        if not member or member.status != "active":
            raise HTTPException(401, "Test actor unavailable.")

        return None, member

    previous = dict(app.dependency_overrides)

    app.dependency_overrides[get_db] = test_db
    app.dependency_overrides[get_auth_context] = test_auth

    try:
        with TestClient(app) as client:
            yield {
                "client": client,
                "engine": engine,
                "users": users,
                "engagement_id": engagement_id,
                "approval_id": approval_id,
                "digest": digest,
            }
    finally:
        app.dependency_overrides.clear()
        app.dependency_overrides.update(previous)
        engine.dispose()


def decide(lab, actor, decision="approved", digest=None):
    headers = {"X-Test-Actor": actor} if actor else {}

    return lab["client"].post(
        f'/api/v1/approvals/{lab["approval_id"]}/decision',
        headers=headers,
        json={
            "decision": decision,
            "expectedScopeDigest": digest or lab["digest"],
            "decisionNote": "Reviewed isolated local test scope.",
        },
    )


def test_assigned_approver_can_approve(lab):
    response = decide(lab, "approver")

    assert response.status_code == 200, response.text

    data = response.json()["data"]

    assert data["status"] == "approved"
    assert data["engagement"]["authorizationStatus"] == "approved"
    assert data["engagement"]["scopePolicy"]["authorization"]["approved"]


def test_assigned_approver_can_reject(lab):
    response = decide(lab, "approver", "rejected")

    assert response.status_code == 200, response.text

    data = response.json()["data"]

    assert data["status"] == "rejected"
    assert not data["engagement"]["scopePolicy"]["authorization"]["approved"]


@pytest.mark.parametrize(
    "role",
    ["admin", "pentester", "developer"],
)
def test_unauthorized_roles_cannot_approve(lab, role):
    response = decide(lab, role)

    assert response.status_code == 403


def test_unassigned_approver_denied(lab):
    response = decide(lab, "other_approver")

    assert response.status_code == 404


def test_unauthenticated_decision_denied(lab):
    response = decide(lab, None)

    assert response.status_code == 401


def test_stale_scope_digest_rejected(lab):
    response = decide(lab, "approver", digest="0" * 64)

    assert response.status_code == 409


def test_duplicate_decision_rejected(lab):
    first = decide(lab, "approver")
    assert first.status_code == 200, first.text

    second = decide(lab, "approver")
    assert second.status_code == 409


def test_expired_scope_rejected(lab):
    with Session(lab["engine"]) as db:
        eng = db.get(Engagement, lab["engagement_id"])
        approval = db.get(
            ScopeApproval,
            lab["approval_id"],
        )

        eng.expires_at = int(time.time()) - 1

        policy = dict(eng.scope_policy)
        policy["expiresAt"] = iso_time(eng.expires_at)

        eng.scope_policy = policy
        eng.scope_digest = digest_scope(policy)
        approval.scope_digest = eng.scope_digest

        lab["digest"] = eng.scope_digest
        db.commit()

    response = decide(lab, "approver")

    assert response.status_code == 409


def test_modified_scope_rejected(lab):
    with Session(lab["engine"]) as db:
        eng = db.get(Engagement, lab["engagement_id"])

        policy = dict(eng.scope_policy)
        policy["allowedOrigins"] = ["http://127.0.0.1:4000"]

        eng.scope_policy = policy
        db.commit()

    response = decide(lab, "approver")

    assert response.status_code == 409


def revise(lab, actor="pentester", **changes):
    from datetime import datetime, timedelta, timezone

    tomorrow = (
        datetime.now(timezone.utc).date()
        + timedelta(days=1)
    )

    payload = {
        "expectedScopeDigest": lab["digest"],
        "approvalReference": "TEST-AUTH-002",
        "expiresAt": tomorrow.isoformat(),
        "allowedOrigins": ["http://127.0.0.1:4000"],
    }

    payload.update(changes)

    return lab["client"].patch(
        f'/api/v1/engagements/{lab["engagement_id"]}/scope',
        headers={"X-Test-Actor": actor},
        json=payload,
    )


def test_revision_invalidates_previous_approval(lab):
    approved = decide(lab, "approver")
    assert approved.status_code == 200, approved.text

    response = revise(lab)
    assert response.status_code == 200, response.text

    data = response.json()["data"]

    assert data["scopeDigest"] != lab["digest"]
    assert data["authorizationStatus"] == "pending_approval"
    assert not data["scopePolicy"]["authorization"]["approved"]

    with Session(lab["engine"]) as db:
        old = db.get(
            ScopeApproval,
            lab["approval_id"],
        )

        assert old.status == "invalidated"

    old_decision = decide(lab, "approver")
    assert old_decision.status_code == 409


def test_revised_scope_can_be_approved(lab):
    changed = revise(lab)
    assert changed.status_code == 200, changed.text

    new_digest = changed.json()["data"]["scopeDigest"]

    response = lab["client"].get(
        "/api/v1/approvals",
        headers={"X-Test-Actor": "approver"},
    )

    assert response.status_code == 200, response.text

    approvals = response.json()["data"]
    assert len(approvals) == 1
    assert approvals[0]["status"] == "pending"

    lab["approval_id"] = approvals[0]["id"]
    lab["digest"] = new_digest

    result = decide(lab, "approver")
    assert result.status_code == 200, result.text

    assert (
        result.json()["data"]["engagement"]["authorizationStatus"]
        == "approved"
    )


def test_stale_scope_revision_rejected(lab):
    response = revise(
        lab,
        expectedScopeDigest="0" * 64,
    )

    assert response.status_code == 409


@pytest.mark.parametrize(
    "role",
    ["admin", "developer", "approver"],
)
def test_scope_revision_role_denied(lab, role):
    response = revise(lab, actor=role)

    assert response.status_code == 403


def test_external_origin_rejected(lab):
    response = revise(
        lab,
        allowedOrigins=["https://example.com"],
    )

    assert response.status_code == 422


def test_expired_revision_rejected(lab):
    response = revise(
        lab,
        expiresAt="2000-01-01",
    )

    assert response.status_code == 422


def test_unapproved_assessment_mode_rejected(lab):
    response = revise(
        lab,
        allowedAssessmentModes=["active_dast"],
    )

    assert response.status_code == 422


def test_each_revision_has_unique_digest(lab):
    first = revise(lab)
    assert first.status_code == 200, first.text

    first_digest = first.json()["data"]["scopeDigest"]

    second = revise(
        lab,
        expectedScopeDigest=first_digest,
    )

    assert second.status_code == 200, second.text

    assert second.json()["data"]["scopeDigest"] != first_digest


def read_audit(lab, actor="admin", **params):
    headers = {"X-Test-Actor": actor} if actor else {}

    return lab["client"].get(
        "/api/v1/audit-logs",
        headers=headers,
        params=params,
    )


def test_audit_engagement_creation(lab):
    from datetime import datetime, timedelta, timezone

    tomorrow = (
        datetime.now(timezone.utc).date()
        + timedelta(days=1)
    )

    response = lab["client"].post(
        "/api/v1/engagements",
        headers={"X-Test-Actor": "pentester"},
        json={
            "name": "Audit Verification Lab",
            "application": "Test Application",
            "organization": "Test Organization",
            "stack": "PHP",
            "environment": "lab",
            "modules": ["web"],
            "leadPentester": lab["users"]["pentester"],
            "ownerDeveloper": lab["users"]["developer"],
            "approver": lab["users"]["approver"],
            "allowedOriginsText": "http://127.0.0.1:3000",
            "androidPackageId": "",
            "approvalReference": "AUDIT-TEST-001",
            "expiresAt": tomorrow.isoformat(),
            "allowCrossOriginRedirects": False,
        },
    )

    assert response.status_code == 201, response.text

    engagement = response.json()["data"]

    result = read_audit(
        lab,
        engagementId=engagement["id"],
    )

    assert result.status_code == 200, result.text

    records = result.json()["data"]["items"]

    assert len(records) == 1
    assert records[0]["eventType"] == "engagement.created"
    assert records[0]["actorId"] == lab["users"]["pentester"]
    assert records[0]["scopeDigest"] == engagement["scopeDigest"]


def test_audit_scope_approval(lab):
    response = decide(lab, "approver")
    assert response.status_code == 200, response.text

    result = read_audit(lab)
    assert result.status_code == 200, result.text

    records = result.json()["data"]["items"]

    assert len(records) == 1
    assert records[0]["eventType"] == "scope.approved"
    assert records[0]["actorId"] == lab["users"]["approver"]
    assert records[0]["actorRole"] == "approver"
    assert records[0]["scopeDigest"] == lab["digest"]
    assert "decisionNote" not in records[0]["details"]


def test_audit_scope_rejection(lab):
    response = decide(lab, "approver", "rejected")
    assert response.status_code == 200, response.text

    records = read_audit(lab).json()["data"]["items"]

    assert len(records) == 1
    assert records[0]["eventType"] == "scope.rejected"


def test_audit_scope_revision_history(lab):
    approved = decide(lab, "approver")
    assert approved.status_code == 200, approved.text

    response = revise(lab)
    assert response.status_code == 200, response.text

    records = read_audit(lab).json()["data"]["items"]

    assert len(records) == 2

    latest = records[0]

    assert latest["eventType"] == "scope.revised"
    assert latest["details"]["previousScopeDigest"] == lab["digest"]
    assert latest["details"]["previousApprovalStatus"] == "approved"
    assert latest["scopeDigest"] != lab["digest"]
    assert records[1]["eventType"] == "scope.approved"


def test_failed_decision_creates_no_success_event(lab):
    response = decide(lab, "pentester")
    assert response.status_code == 403

    response = decide(lab, "approver", digest="0" * 64)
    assert response.status_code == 409

    records = read_audit(lab).json()["data"]["items"]

    assert records == []


@pytest.mark.parametrize(
    "role",
    ["pentester", "developer", "approver"],
)
def test_audit_access_denied(lab, role):
    response = read_audit(lab, actor=role)

    assert response.status_code == 403


def test_unauthenticated_audit_access_denied(lab):
    response = read_audit(lab, actor=None)

    assert response.status_code == 401


def test_audit_pagination(lab):
    assert decide(lab, "approver").status_code == 200
    assert revise(lab).status_code == 200

    first = read_audit(lab, limit=1).json()["data"]

    assert len(first["items"]) == 1
    assert first["nextBeforeId"] is not None

    second = read_audit(
        lab,
        limit=1,
        beforeId=first["nextBeforeId"],
    ).json()["data"]

    assert len(second["items"]) == 1
    assert first["items"][0]["id"] != second["items"][0]["id"]
    assert second["nextBeforeId"] is None

    empty = read_audit(
        lab,
        engagementId="nonexistent-engagement",
    ).json()["data"]

    assert empty["items"] == []


def test_audit_failure_rolls_back_approval(lab):
    from sqlalchemy import event

    def reject_audit_insert(
        conn,
        cursor,
        statement,
        parameters,
        context,
        executemany,
    ):
        if statement.lstrip().lower().startswith(
            "insert into audit_events"
        ):
            raise RuntimeError("Simulated audit storage failure")

    event.listen(
        lab["engine"],
        "before_cursor_execute",
        reject_audit_insert,
    )

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated audit storage failure",
        ):
            decide(lab, "approver")

    finally:
        event.remove(
            lab["engine"],
            "before_cursor_execute",
            reject_audit_insert,
        )

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        approval = db.get(
            ScopeApproval,
            lab["approval_id"],
        )

        assert engagement.status == "awaiting_approval"
        assert approval.status == "pending"

    records = read_audit(lab).json()["data"]["items"]

    assert records == []
