import time

from uuid import uuid4

import pytest

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement
from app.models.user import User

if __package__:
    from .test_assessment_jobs import (
        lab,
        repository,
        job_lab,
        approved_job_lab,
        submit,
        job_url,
    )
else:
    from test_assessment_jobs import (
        lab,
        repository,
        job_lab,
        approved_job_lab,
        submit,
        job_url,
    )


@pytest.fixture
def queued_job(approved_job_lab):
    lab, staged = approved_job_lab

    response = submit(approved_job_lab)

    assert response.status_code == 201, response.text

    return lab, staged, response.json()["data"]


def cancel(queued_job, actor="pentester"):
    lab, _, job = queued_job

    return lab["client"].post(
        f"{job_url(lab)}/{job['id']}/cancel",
        headers={"X-Test-Actor": actor} if actor else {},
    )


def cancellation_events(lab):
    with Session(lab["engine"]) as db:
        return db.scalars(
            select(AuditEvent).where(
                AuditEvent.event_type
                == "assessment_job.cancelled"
            )
        ).all()


def test_cancel_and_resubmit(queued_job):
    lab, staged, original = queued_job

    response = cancel(queued_job)

    assert response.status_code == 200, response.text

    cancelled = response.json()["data"]

    assert cancelled["id"] == original["id"]
    assert cancelled["status"] == "cancelled"
    assert cancelled["finishedAt"] is not None
    assert cancelled["startedAt"] is None
    assert cancelled["failureCode"] is None

    events = cancellation_events(lab)

    assert len(events) == 1

    audit = events[0]

    assert audit.actor_id == lab["users"]["pentester"]
    assert audit.scope_digest == original["scopeDigest"]

    assert audit.details["jobId"] == original["id"]
    assert audit.details["previousStatus"] == "queued"
    assert audit.details["status"] == "cancelled"

    assert cancel(queued_job).status_code == 409
    assert len(cancellation_events(lab)) == 1

    response = submit((lab, staged))

    assert response.status_code == 201, response.text
    assert response.json()["data"]["id"] != original["id"]


@pytest.mark.parametrize(
    "actor, expected",
    [
        (None, 401),
        ("admin", 403),
        ("developer", 403),
        ("approver", 403),
    ],
)
def test_cancellation_permissions(
    queued_job,
    actor,
    expected,
):
    lab, _, original = queued_job

    response = cancel(queued_job, actor)

    assert response.status_code == expected

    with Session(lab["engine"]) as db:
        assert db.get(
            AssessmentJob,
            original["id"],
        ).status == "queued"

    assert cancellation_events(lab) == []


def test_unassigned_pentester_denied(queued_job):
    lab, _, original = queued_job

    other_id = str(uuid4())

    with Session(lab["engine"]) as db:
        db.add(
            User(
                id=other_id,
                name="Other Cancellation Pentester",
                email="othercancel@example.com",
                password_hash="test-only-unused",
                role="pentester",
                team="Test Lab",
                status="active",
            )
        )

        db.commit()

    lab["users"]["othercancel"] = other_id

    response = cancel(
        queued_job,
        actor="othercancel",
    )

    assert response.status_code == 404

    with Session(lab["engine"]) as db:
        assert db.get(
            AssessmentJob,
            original["id"],
        ).status == "queued"

    assert cancellation_events(lab) == []


def test_wrong_engagement_rejected(queued_job):
    lab, _, original = queued_job

    response = lab["client"].post(
        f"/api/v1/engagements/{uuid4()}"
        f"/assessment-jobs/{original['id']}/cancel",
        headers={"X-Test-Actor": "pentester"},
    )

    assert response.status_code == 404
    assert cancellation_events(lab) == []


def test_unknown_job_rejected(queued_job):
    lab, _, _ = queued_job

    response = lab["client"].post(
        f"{job_url(lab)}/{uuid4()}/cancel",
        headers={"X-Test-Actor": "pentester"},
    )

    assert response.status_code == 404
    assert cancellation_events(lab) == []


@pytest.mark.parametrize(
    "status",
    [
        "running",
        "completed",
        "failed",
        "cancelled",
        "blocked",
    ],
)
def test_nonqueued_job_cannot_be_cancelled(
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

        if status == "running":
            job.started_at = int(time.time())

        else:
            job.finished_at = int(time.time())

        db.commit()

    response = cancel(queued_job)

    assert response.status_code == 409

    with Session(lab["engine"]) as db:
        assert db.get(
            AssessmentJob,
            original["id"],
        ).status == status

    assert cancellation_events(lab) == []


def test_expired_scope_does_not_prevent_cancellation(
    queued_job,
):
    lab, _, _ = queued_job

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        engagement.expires_at = int(time.time()) - 1

        db.commit()

    response = cancel(queued_job)

    assert response.status_code == 200
    assert response.json()["data"]["status"] == "cancelled"


def test_cancellation_audit_failure_rolls_back(
    queued_job,
):
    lab, _, original = queued_job

    def fail_after_flush(session, context):
        if session.get_bind() is not lab["engine"]:
            return

        if any(
            isinstance(obj, AuditEvent)
            for obj in session.new
        ):
            status = session.connection().execute(
                select(AssessmentJob.status).where(
                    AssessmentJob.id == original["id"]
                )
            ).scalar_one()

            assert status == "cancelled"

            raise RuntimeError(
                "Simulated cancellation audit failure"
            )

    event.listen(
        Session,
        "after_flush",
        fail_after_flush,
    )

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated cancellation audit failure",
        ):
            cancel(queued_job)

    finally:
        event.remove(
            Session,
            "after_flush",
            fail_after_flush,
        )

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        assert job.status == "queued"
        assert job.finished_at is None

    assert cancellation_events(lab) == []

    assert cancel(queued_job).status_code == 200
    assert len(cancellation_events(lab)) == 1
