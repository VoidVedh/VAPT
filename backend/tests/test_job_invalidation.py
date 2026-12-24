import shutil
import time

from datetime import datetime, timedelta, timezone

import pytest

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement, ScopeApproval

if __package__:
    from .test_assessment_jobs import (
        lab, repository, job_lab, approved_job_lab,
        submit, revise, decide, storage,
        bind_snapshot, select_current_approval,
    )
    from .test_job_cancellation import queued_job
else:
    from test_assessment_jobs import (
        lab, repository, job_lab, approved_job_lab,
        submit, revise, decide, storage,
        bind_snapshot, select_current_approval,
    )
    from test_job_cancellation import queued_job


def job_state(lab, job_id):
    with Session(lab["engine"]) as db:
        job = db.get(AssessmentJob, job_id)

        return {
            "status": job.status,
            "scopeDigest": job.scope_digest,
            "failureCode": job.failure_code,
            "startedAt": job.started_at,
            "finishedAt": job.finished_at,
        }


def blocked_events(lab):
    with Session(lab["engine"]) as db:
        return db.scalars(
            select(AuditEvent).where(
                AuditEvent.event_type
                == "assessment_job.blocked"
            )
        ).all()


def test_scope_revision_blocks_queued_job(queued_job):
    lab, _, original = queued_job

    response = revise(lab)

    assert response.status_code == 200, response.text

    revised = response.json()["data"]

    state = job_state(lab, original["id"])

    assert state["status"] == "blocked"
    assert state["failureCode"] == "SCOPE_CHANGED"
    assert state["scopeDigest"] == original["scopeDigest"]
    assert state["finishedAt"] is not None
    assert state["startedAt"] is None

    events = blocked_events(lab)

    assert len(events) == 1

    audit = events[0]

    assert audit.actor_id == lab["users"]["pentester"]
    assert audit.scope_digest == original["scopeDigest"]

    assert audit.details["jobId"] == original["id"]
    assert audit.details["previousStatus"] == "queued"
    assert audit.details["status"] == "blocked"

    assert (
        audit.details["supersedingScopeDigest"]
        == revised["scopeDigest"]
    )


def test_new_approval_allows_resubmission(queued_job):
    lab, staged, original = queued_job

    assert revise(lab).status_code == 200

    select_current_approval(lab)

    assert submit((lab, staged)).status_code == 409

    assert decide(lab, "approver").status_code == 200

    response = submit((lab, staged))

    assert response.status_code == 201, response.text

    new_job = response.json()["data"]

    assert new_job["id"] != original["id"]
    assert new_job["scopeDigest"] != original["scopeDigest"]
    assert new_job["approvalId"] != original["approvalId"]

    assert job_state(
        lab,
        original["id"],
    )["status"] == "blocked"

    assert new_job["status"] == "queued"


def test_failed_scope_revision_preserves_queued_job(
    queued_job,
):
    lab, _, original = queued_job

    response = revise(
        lab,
        expectedScopeDigest="0" * 64,
    )

    assert response.status_code == 409

    assert job_state(
        lab,
        original["id"],
    )["status"] == "queued"

    assert blocked_events(lab) == []


@pytest.mark.parametrize(
    "status",
    [
        "completed",
        "failed",
        "cancelled",
        "blocked",
    ],
)
def test_terminal_jobs_are_preserved(
    queued_job,
    status,
):
    lab, _, original = queued_job

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.status = status
        # Synthetic terminal-state fixture only.
        if job.status == "completed":
            job.evidence_manifest_sha256 = "a" * 64
            job.evidence_artifact_count = 17
            job.coverage_status = "review_required"
        job.finished_at = int(time.time())

        if status in ("completed", "failed"):
            job.started_at = job.created_at

        db.commit()

    before = job_state(
        lab,
        original["id"],
    )

    assert revise(lab).status_code == 200

    assert job_state(
        lab,
        original["id"],
    ) == before

    assert blocked_events(lab) == []


def test_running_job_not_falsely_marked_stopped(
    queued_job,
):
    lab, _, original = queued_job

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.status = "running"
        job.started_at = int(time.time())

        db.commit()

    assert revise(lab).status_code == 200

    state = job_state(lab, original["id"])

    assert state["status"] == "running"
    assert state["finishedAt"] is None
    assert blocked_events(lab) == []


def test_removing_snapshot_blocks_queued_job(queued_job):
    lab, staged, original = queued_job

    response = revise(
        lab,
        sourceSnapshotId=None,
    )

    assert response.status_code == 200

    assert job_state(
        lab,
        original["id"],
    )["status"] == "blocked"

    select_current_approval(lab)

    assert decide(lab, "approver").status_code == 200

    assert submit((lab, staged)).status_code == 409


def test_blocking_audit_failure_rolls_back_revision(
    queued_job,
):
    lab, _, original = queued_job

    previous_digest = lab["digest"]
    previous_approval = lab["approval_id"]

    def fail_after_flush(session, context):
        if session.get_bind() is not lab["engine"]:
            return

        if any(
            isinstance(obj, AuditEvent)
            and obj.event_type == "assessment_job.blocked"
            for obj in session.new
        ):
            status = session.connection().execute(
                select(AssessmentJob.status).where(
                    AssessmentJob.id == original["id"]
                )
            ).scalar_one()

            assert status == "blocked"

            raise RuntimeError(
                "Simulated job invalidation audit failure"
            )

    event.listen(
        Session,
        "after_flush",
        fail_after_flush,
    )

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated job invalidation audit failure",
        ):
            revise(lab)

    finally:
        event.remove(
            Session,
            "after_flush",
            fail_after_flush,
        )

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        approval = db.get(
            ScopeApproval,
            previous_approval,
        )

        assert engagement.scope_digest == previous_digest
        assert engagement.status == "active"
        assert approval.status == "approved"

    assert job_state(
        lab,
        original["id"],
    )["status"] == "queued"

    assert blocked_events(lab) == []


def test_other_engagement_job_is_preserved(queued_job):
    lab, _, original = queued_job

    users = lab["users"]

    response = lab["client"].post(
        "/api/v1/engagements",
        headers={"X-Test-Actor": "pentester"},
        json={
            "name": "Independent Assessment Lab",
            "application": "Second Synthetic Application",
            "organization": "Test Organization",
            "stack": "PHP",
            "environment": "lab",
            "modules": ["web"],
            "leadPentester": users["pentester"],
            "ownerDeveloper": users["developer"],
            "approver": users["approver"],
            "allowedOriginsText": "http://127.0.0.1:3000",
            "androidPackageId": "",
            "approvalReference": "ISOLATION-TEST-001",
            "expiresAt": (
                datetime.now(timezone.utc).date()
                + timedelta(days=1)
            ).isoformat(),
            "allowCrossOriginRedirects": False,
        },
    )

    assert response.status_code == 201, response.text

    engagement = response.json()["data"]

    other = dict(
        lab,
        engagement_id=engagement["id"],
        digest=engagement["scopeDigest"],
    )

    select_current_approval(other)

    intake = storage.INTAKE / other["engagement_id"]
    intake.mkdir(mode=0o700, parents=True)

    shutil.copytree(
        storage.INTAKE
        / lab["engagement_id"]
        / "repository",
        intake / "repository",
    )

    metadata = storage.stage_snapshot(
        other["engagement_id"]
    )

    snapshot_id = metadata["snapshot_id"]

    second_staged = {
        "data": metadata,
        "archive": storage.STORE / f"{snapshot_id}.tar",
        "manifest": storage.STORE / f"{snapshot_id}.json",
        "url": (
            f"/api/v1/engagements/{other['engagement_id']}"
            "/source-snapshots"
        ),
        "payload": {
            "snapshotId": snapshot_id,
            "expectedScopeDigest": other["digest"],
        },
    }

    bind_snapshot(other, second_staged)
    select_current_approval(other)

    assert decide(other, "approver").status_code == 200

    response = submit((other, second_staged))

    assert response.status_code == 201, response.text

    other_job = response.json()["data"]

    assert revise(lab).status_code == 200

    assert job_state(
        lab,
        original["id"],
    )["status"] == "blocked"

    assert job_state(
        other,
        other_job["id"],
    )["status"] == "queued"

    assert len(blocked_events(lab)) == 1
