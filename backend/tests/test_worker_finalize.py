import json
import time

from dataclasses import replace
from uuid import uuid4

import pytest

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent

from app.services.worker_finalize import (
    finalize_unsuccessful_job,
)

from app.services.worker_lease import LeaseRejected

if __package__:
    from .test_assessment_jobs import (
        lab, repository, job_lab,
        approved_job_lab, submit, revise,
    )
    from .test_job_cancellation import queued_job
    from .test_worker_lease import claimed_job
else:
    from test_assessment_jobs import (
        lab, repository, job_lab,
        approved_job_lab, submit, revise,
    )
    from test_job_cancellation import queued_job
    from test_worker_lease import claimed_job


def finalize(
    claimed_job,
    reason="SCANNER_FAILED",
    stopped=True,
    ownership=None,
):
    lab, _, _, original_claim = claimed_job

    with Session(lab["engine"]) as db:
        return finalize_unsuccessful_job(
            db,
            ownership or original_claim,
            reason=reason,
            processes_stopped=stopped,
        )


def job_state(lab, job_id):
    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            job_id,
        )

        return {
            "status": job.status,
            "workerId": job.worker_id,
            "claimHash": job.claim_token_sha256,
            "heartbeatAt": job.heartbeat_at,
            "leaseExpiresAt": job.lease_expires_at,
            "startedAt": job.started_at,
            "finishedAt": job.finished_at,
            "failureCode": job.failure_code,
        }


def finalization_events(lab):
    with Session(lab["engine"]) as db:
        return db.scalars(
            select(AuditEvent).where(
                AuditEvent.event_type.in_([
                    "assessment_job.failed",
                    "assessment_job.blocked",
                ])
            )
        ).all()


def test_failure_clears_lease_and_allows_resubmission(
    claimed_job,
):
    lab, staged, original, ownership = claimed_job

    before = job_state(
        lab,
        original["id"],
    )

    result = finalize(claimed_job)

    assert result.status == "failed"
    assert result.failure_code == "SCANNER_FAILED"

    after = job_state(
        lab,
        original["id"],
    )

    assert after["status"] == "failed"
    assert after["claimHash"] is None
    assert after["leaseExpiresAt"] is None
    assert after["finishedAt"] is not None

    assert after["workerId"] == before["workerId"]
    assert after["heartbeatAt"] == before["heartbeatAt"]
    assert after["startedAt"] == before["startedAt"]

    events = finalization_events(lab)

    assert len(events) == 1

    audit = events[0]

    assert audit.actor_id == ownership.worker_id

    assert (
        ownership.claim_token
        not in json.dumps(audit.details)
    )

    assert (
        before["claimHash"]
        not in json.dumps(audit.details)
    )

    with pytest.raises(LeaseRejected):
        finalize(claimed_job)

    assert len(finalization_events(lab)) == 1

    response = submit(
        (lab, staged)
    )

    assert response.status_code == 201


@pytest.mark.parametrize(
    "reason, status",
    [
        ("SCANNER_TIMEOUT", "failed"),
        ("EVIDENCE_VERIFICATION_FAILED", "failed"),
        ("SNAPSHOT_INTEGRITY_FAILED", "blocked"),
        ("AUTHORIZATION_INVALID", "blocked"),
    ],
)
def test_failure_reason_controls_final_status(
    claimed_job,
    reason,
    status,
):
    lab, _, original, _ = claimed_job

    result = finalize(
        claimed_job,
        reason=reason,
    )

    assert result.status == status
    assert result.failure_code == reason

    state = job_state(
        lab,
        original["id"],
    )

    assert state["status"] == status
    assert state["claimHash"] is None


def test_expired_lease_can_finalize_after_stop(
    claimed_job,
):
    lab, _, original, _ = claimed_job

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.lease_expires_at = int(time.time()) - 1

        db.commit()

    result = finalize(
        claimed_job,
        reason="WORKER_LEASE_EXPIRED",
    )

    assert result.status == "blocked"

    audit = finalization_events(lab)[0]

    assert audit.details["leaseWasExpired"] is True


def test_scope_change_allows_safe_blocking(
    claimed_job,
):
    lab, _, original, _ = claimed_job

    assert revise(lab).status_code == 200

    assert job_state(
        lab,
        original["id"],
    )["status"] == "running"

    result = finalize(
        claimed_job,
        reason="SCOPE_CHANGED",
    )

    assert result.status == "blocked"


@pytest.mark.parametrize(
    "confirmation",
    [False, None, 1],
)
def test_process_stop_confirmation_required(
    claimed_job,
    confirmation,
):
    lab, _, original, _ = claimed_job

    before = job_state(
        lab,
        original["id"],
    )

    with pytest.raises(
        ValueError,
        match="termination must be confirmed",
    ):
        finalize(
            claimed_job,
            stopped=confirmation,
        )

    assert job_state(
        lab,
        original["id"],
    ) == before

    assert finalization_events(lab) == []


@pytest.mark.parametrize(
    "reason",
    [
        "completed",
        "SUCCESS",
        "UNSUPPORTED_REASON",
    ],
)
def test_unsupported_outcomes_rejected(
    claimed_job,
    reason,
):
    lab, _, original, _ = claimed_job

    before = job_state(
        lab,
        original["id"],
    )

    with pytest.raises(
        ValueError,
        match="Unsupported assessment failure reason",
    ):
        finalize(
            claimed_job,
            reason=reason,
        )

    assert job_state(
        lab,
        original["id"],
    ) == before

    assert finalization_events(lab) == []


@pytest.mark.parametrize(
    "attribute, value",
    [
        ("worker_id", str(uuid4())),
        ("claim_token", "invalid-token"),
        ("snapshot_id", str(uuid4())),
    ],
)
def test_invalid_worker_ownership_rejected(
    claimed_job,
    attribute,
    value,
):
    lab, _, original, ownership = claimed_job

    before = job_state(
        lab,
        original["id"],
    )

    invalid_claim = replace(
        ownership,
        **{attribute: value},
    )

    with pytest.raises(LeaseRejected):
        finalize(
            claimed_job,
            ownership=invalid_claim,
        )

    assert job_state(
        lab,
        original["id"],
    ) == before

    assert finalization_events(lab) == []


def test_finalization_audit_failure_rolls_back(
    claimed_job,
):
    lab, _, original, _ = claimed_job

    before = job_state(
        lab,
        original["id"],
    )

    def fail_after_flush(session, context):
        if session.get_bind() is not lab["engine"]:
            return

        if any(
            isinstance(obj, AuditEvent)
            and obj.event_type == "assessment_job.failed"
            for obj in session.new
        ):
            status = session.connection().execute(
                select(AssessmentJob.status).where(
                    AssessmentJob.id == original["id"]
                )
            ).scalar_one()

            assert status == "failed"

            raise RuntimeError(
                "Simulated finalization audit failure"
            )

    event.listen(
        Session,
        "after_flush",
        fail_after_flush,
    )

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated finalization audit failure",
        ):
            finalize(claimed_job)

    finally:
        event.remove(
            Session,
            "after_flush",
            fail_after_flush,
        )

    assert job_state(
        lab,
        original["id"],
    ) == before

    assert finalization_events(lab) == []

    assert finalize(claimed_job).status == "failed"


def test_finalization_requires_fresh_session(
    claimed_job,
):
    lab, _, original, ownership = claimed_job

    with Session(lab["engine"]) as db:
        db.get(
            AssessmentJob,
            original["id"],
        )

        with pytest.raises(
            ValueError,
            match="fresh database session",
        ):
            finalize_unsuccessful_job(
                db,
                ownership,
                reason="SCANNER_FAILED",
                processes_stopped=True,
            )
