import hashlib
import json
import time

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.api.engagements import digest_scope
from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement, ScopeApproval
from app.models.user import User

if __package__:
    from .test_snapshot_registration import (
        lab, repository, register, decide, revise, storage
    )
    from .test_snapshot_binding import (
        bind_snapshot, select_current_approval, tamper_archive
    )
else:
    from test_snapshot_registration import (
        lab, repository, register, decide, revise, storage
    )
    from test_snapshot_binding import (
        bind_snapshot, select_current_approval, tamper_archive
    )


@pytest.fixture
def job_lab(lab, repository, tmp_path, monkeypatch):
    users = lab["users"]

    response = lab["client"].post(
        "/api/v1/engagements",
        headers={"X-Test-Actor": "pentester"},
        json={
            "name": "Assessment Job Lab",
            "application": "Synthetic PHP Application",
            "organization": "Test Organization",
            "stack": "PHP",
            "environment": "lab",
            "modules": ["web"],
            "leadPentester": users["pentester"],
            "ownerDeveloper": users["developer"],
            "approver": users["approver"],
            "allowedOriginsText": "http://127.0.0.1:3000",
            "androidPackageId": "",
            "approvalReference": "JOB-TEST-001",
            "expiresAt": (
                datetime.now(timezone.utc).date()
                + timedelta(days=1)
            ).isoformat(),
            "allowCrossOriginRedirects": False,
        },
    )

    assert response.status_code == 201, response.text

    engagement = response.json()["data"]

    lab["engagement_id"] = engagement["id"]
    lab["digest"] = engagement["scopeDigest"]

    select_current_approval(lab)

    root = tmp_path.resolve() / "job-data"
    root.mkdir(mode=0o700)

    for attribute, directory in (
        ("DATA_ROOT", root),
        ("INTAKE", root / "source-intake"),
        ("STORE", root / "source-snapshots"),
    ):
        monkeypatch.setattr(storage, attribute, directory)

    intake = storage.INTAKE / lab["engagement_id"]
    intake.mkdir(mode=0o700, parents=True)

    repository.rename(intake / "repository")

    metadata = storage.stage_snapshot(
        lab["engagement_id"]
    )

    snapshot_id = metadata["snapshot_id"]

    staged = {
        "data": metadata,
        "archive": storage.STORE / f"{snapshot_id}.tar",
        "manifest": storage.STORE / f"{snapshot_id}.json",
        "url": (
            f"/api/v1/engagements/{lab['engagement_id']}"
            "/source-snapshots"
        ),
        "payload": {
            "snapshotId": snapshot_id,
            "expectedScopeDigest": lab["digest"],
        },
    }

    return lab, staged


@pytest.fixture
def approved_job_lab(job_lab):
    lab, staged = job_lab

    bind_snapshot(lab, staged)

    select_current_approval(lab)

    response = decide(lab, "approver")

    assert response.status_code == 200, response.text

    return lab, staged


def job_url(lab):
    return (
        f"/api/v1/engagements/{lab['engagement_id']}"
        "/assessment-jobs"
    )


def submit(job_lab, actor="pentester", **changes):
    lab, staged = job_lab

    payload = {
        "snapshotId": staged["data"]["snapshot_id"],
        "expectedScopeDigest": lab["digest"],
        "mode": "web_source",
    }

    payload.update(changes)

    return lab["client"].post(
        job_url(lab),
        headers={"X-Test-Actor": actor} if actor else {},
        json=payload,
    )


def job_counts(lab):
    with Session(lab["engine"]) as db:
        jobs = db.scalars(
            select(AssessmentJob.id)
        ).all()

        events = db.scalars(
            select(AuditEvent.id).where(
                AuditEvent.event_type
                == "assessment_job.queued"
            )
        ).all()

        return len(jobs), len(events)


def test_queue_list_detail_and_audit(approved_job_lab):
    lab, staged = approved_job_lab

    response = submit(approved_job_lab)

    assert response.status_code == 201, response.text

    job = response.json()["data"]

    assert job["status"] == "queued"
    assert job["mode"] == "web_source"
    assert job["startedAt"] is None
    assert job["finishedAt"] is None
    assert job["failureCode"] is None

    assert job["snapshotId"] == staged["data"]["snapshot_id"]
    assert job["approvalId"] == lab["approval_id"]
    assert job["scopeDigest"] == lab["digest"]

    assert job_counts(lab) == (1, 1)

    result = lab["client"].get(
        job_url(lab),
        headers={"X-Test-Actor": "developer"},
    )

    assert result.status_code == 200
    assert result.json()["data"] == [job]

    result = lab["client"].get(
        f"{job_url(lab)}/{job['id']}",
        headers={"X-Test-Actor": "pentester"},
    )

    assert result.status_code == 200
    assert result.json()["data"] == job
    assert str(storage.STORE) not in result.text

    with Session(lab["engine"]) as db:
        audit = db.scalars(
            select(AuditEvent).where(
                AuditEvent.event_type
                == "assessment_job.queued"
            )
        ).one()

        assert audit.details["jobId"] == job["id"]

        assert (
            audit.details["sourceSnapshot"]["archiveSha256"]
            == staged["data"]["archive_sha256"]
        )


@pytest.mark.parametrize(
    "actor, expected",
    [
        (None, 401),
        ("admin", 403),
        ("developer", 403),
        ("approver", 403),
    ],
)
def test_job_submission_permissions(
    approved_job_lab, actor, expected
):
    lab, _ = approved_job_lab

    response = submit(approved_job_lab, actor=actor)

    assert response.status_code == expected
    assert job_counts(lab) == (0, 0)


def test_unassigned_pentester_denied(approved_job_lab):
    lab, _ = approved_job_lab

    other_id = str(uuid4())

    with Session(lab["engine"]) as db:
        db.add(
            User(
                id=other_id,
                name="Other Job Pentester",
                email="otherjob@example.com",
                password_hash="test-only-unused",
                role="pentester",
                team="Test Lab",
                status="active",
            )
        )
        db.commit()

    lab["users"]["otherjob"] = other_id

    response = submit(
        approved_job_lab,
        actor="otherjob",
    )

    assert response.status_code == 404
    assert job_counts(lab) == (0, 0)


def test_pending_scope_rejected(job_lab):
    lab, staged = job_lab

    bind_snapshot(lab, staged)
    select_current_approval(lab)

    response = submit(job_lab)

    assert response.status_code == 409
    assert job_counts(lab) == (0, 0)


def test_planning_approval_without_binding_rejected(job_lab):
    lab, staged = job_lab

    assert register(lab, staged).status_code == 201
    assert decide(lab, "approver").status_code == 200

    response = submit(job_lab)

    assert response.status_code == 409
    assert job_counts(lab) == (0, 0)


def test_stale_scope_digest_rejected(approved_job_lab):
    lab, _ = approved_job_lab

    response = submit(
        approved_job_lab,
        expectedScopeDigest="0" * 64,
    )

    assert response.status_code == 409
    assert job_counts(lab) == (0, 0)


def test_unapproved_snapshot_rejected(approved_job_lab):
    lab, _ = approved_job_lab

    response = submit(
        approved_job_lab,
        snapshotId=str(uuid4()),
    )

    assert response.status_code == 409
    assert job_counts(lab) == (0, 0)


def test_modified_archive_rejected(approved_job_lab):
    lab, staged = approved_job_lab

    tamper_archive(staged)

    response = submit(approved_job_lab)

    assert response.status_code == 409
    assert job_counts(lab) == (0, 0)


def test_modified_archive_and_manifest_rejected(
    approved_job_lab,
):
    lab, staged = approved_job_lab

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
        metadata["snapshot_id"]
    )

    assert (
        verified["archive_sha256"]
        == metadata["archive_sha256"]
    )

    response = submit(approved_job_lab)

    assert response.status_code == 409
    assert job_counts(lab) == (0, 0)


def test_expired_authorization_rejected(approved_job_lab):
    lab, _ = approved_job_lab

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        engagement.expires_at = int(time.time()) - 1
        db.commit()

    response = submit(approved_job_lab)

    assert response.status_code == 409
    assert job_counts(lab) == (0, 0)


def test_scope_revision_requires_new_approval(
    approved_job_lab,
):
    lab, _ = approved_job_lab

    previous_digest = lab["digest"]

    assert revise(lab).status_code == 200

    select_current_approval(lab)

    assert submit(
        approved_job_lab,
        expectedScopeDigest=previous_digest,
    ).status_code == 409

    assert submit(approved_job_lab).status_code == 409

    assert job_counts(lab) == (0, 0)


def test_duplicate_active_job_rejected(approved_job_lab):
    lab, _ = approved_job_lab

    assert submit(approved_job_lab).status_code == 201
    assert submit(approved_job_lab).status_code == 409

    assert job_counts(lab) == (1, 1)


def test_job_visibility_is_engagement_scoped(
    approved_job_lab,
):
    lab, _ = approved_job_lab

    response = submit(approved_job_lab)

    assert response.status_code == 201

    job_id = response.json()["data"]["id"]

    for url in (
        job_url(lab),
        f"{job_url(lab)}/{job_id}",
    ):
        result = lab["client"].get(
            url,
            headers={"X-Test-Actor": "other_approver"},
        )

        assert result.status_code == 404


@pytest.mark.parametrize(
    "changes",
    [
        {"mode": "active_dast"},
        {"command": "not-allowed"},
        {"sourcePath": "not-allowed"},
        {"expectedScopeDigest": "invalid"},
    ],
)
def test_invalid_job_payload_rejected(
    approved_job_lab, changes
):
    lab, _ = approved_job_lab

    response = submit(
        approved_job_lab,
        **changes,
    )

    assert response.status_code == 422
    assert job_counts(lab) == (0, 0)


def test_audit_failure_rolls_back_job(approved_job_lab):
    lab, _ = approved_job_lab

    def fail_after_flush(session, context):
        if session.get_bind() is not lab["engine"]:
            return

        if any(
            isinstance(obj, AuditEvent)
            for obj in session.new
        ):
            job = session.connection().execute(
                select(AssessmentJob.id)
            ).scalar_one()

            assert job is not None

            raise RuntimeError(
                "Simulated job audit failure"
            )

    event.listen(
        Session,
        "after_flush",
        fail_after_flush,
    )

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated job audit failure",
        ):
            submit(approved_job_lab)

    finally:
        event.remove(
            Session,
            "after_flush",
            fail_after_flush,
        )

    assert job_counts(lab) == (0, 0)

    assert submit(approved_job_lab).status_code == 201


def test_insufficient_assessment_modes_rejected(
    approved_job_lab,
):
    lab, _ = approved_job_lab

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        approval = db.get(
            ScopeApproval,
            lab["approval_id"],
        )

        policy = dict(engagement.scope_policy)

        policy["allowedAssessmentModes"] = [
            "api_discovery"
        ]

        digest = digest_scope(policy)

        engagement.scope_policy = policy
        engagement.scope_digest = digest
        approval.scope_digest = digest

        db.commit()

    lab["digest"] = digest

    response = submit(approved_job_lab)

    assert response.status_code == 409
    assert "modes" in response.json()["detail"]

    assert job_counts(lab) == (0, 0)


def test_job_pagination_limits(approved_job_lab):
    lab, _ = approved_job_lab

    result = lab["client"].get(
        job_url(lab),
        headers={"X-Test-Actor": "pentester"},
        params={"limit": 101},
    )

    assert result.status_code == 422
