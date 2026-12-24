import sqlite3
import time

from contextlib import closing
from dataclasses import replace
from uuid import uuid4

import pytest

from sqlalchemy.orm import Session

from app.api.engagements import digest_scope, iso_time
from app.models.assessment_job import AssessmentJob
from app.models.engagement import Engagement, ScopeApproval

from app.services import worker_lease

from app.services.worker_lease import (
    LeaseRejected,
    renew_worker_lease,
)

from app.services.worker_claim import (
    WorkerQueueBusy,
    claim_queued_job,
    LEASE_SECONDS,
)

if __package__:
    from .test_assessment_jobs import (
        lab, repository, job_lab,
        approved_job_lab, revise,
    )
    from .test_job_cancellation import queued_job
    from .test_worker_claim import (
        claim, create_file_backed_job,
    )
    from .test_queue_concurrency import file_job_db
else:
    from test_assessment_jobs import (
        lab, repository, job_lab,
        approved_job_lab, revise,
    )
    from test_job_cancellation import queued_job
    from test_worker_claim import (
        claim, create_file_backed_job,
    )
    from test_queue_concurrency import file_job_db


@pytest.fixture
def claimed_job(queued_job):
    lab, staged, original = queued_job

    ownership = claim(
        lab,
        original["id"],
    )

    assert ownership is not None

    return lab, staged, original, ownership


def renew(lab, ownership):
    with Session(lab["engine"]) as db:
        return renew_worker_lease(
            db,
            ownership,
        )


def lease_state(engine, job_id):
    with Session(engine) as db:
        job = db.get(
            AssessmentJob,
            job_id,
        )

        return {
            "status": job.status,
            "workerId": job.worker_id,
            "heartbeatAt": job.heartbeat_at,
            "leaseExpiresAt": job.lease_expires_at,
            "finishedAt": job.finished_at,
        }


def assert_rejection(lab, ownership, reason):
    before = lease_state(
        lab["engine"],
        ownership.job_id,
    )

    with pytest.raises(LeaseRejected) as error:
        renew(lab, ownership)

    assert error.value.reason == reason

    assert lease_state(
        lab["engine"],
        ownership.job_id,
    ) == before


def test_valid_worker_renews_lease(
    claimed_job,
    monkeypatch,
):
    lab, _, original, ownership = claimed_job

    before = lease_state(
        lab["engine"],
        original["id"],
    )

    new_time = before["heartbeatAt"] + 10

    with monkeypatch.context() as patch:
        patch.setattr(
            worker_lease.time,
            "time",
            lambda: new_time,
        )

        result = renew(
            lab,
            ownership,
        )

    assert result.job_id == original["id"]
    assert result.heartbeat_at == new_time

    assert result.lease_expires_at == (
        new_time + LEASE_SECONDS
    )

    assert (
        result.lease_expires_at
        > before["leaseExpiresAt"]
    )

    after = lease_state(
        lab["engine"],
        original["id"],
    )

    assert after["workerId"] == before["workerId"]
    assert after["status"] == "running"


@pytest.mark.parametrize(
    "attribute, value, reason",
    [
        (
            "worker_id",
            str(uuid4()),
            "WORKER_OWNERSHIP_MISMATCH",
        ),
        (
            "claim_token",
            "invalid-token",
            "WORKER_TOKEN_INVALID",
        ),
        (
            "scope_digest",
            "0" * 64,
            "WORKER_OWNERSHIP_MISMATCH",
        ),
        (
            "snapshot_id",
            str(uuid4()),
            "WORKER_OWNERSHIP_MISMATCH",
        ),
    ],
)
def test_invalid_ownership_rejected(
    claimed_job,
    attribute,
    value,
    reason,
):
    lab, _, _, ownership = claimed_job

    invalid_claim = replace(
        ownership,
        **{attribute: value},
    )

    assert_rejection(
        lab,
        invalid_claim,
        reason,
    )


def test_expired_lease_cannot_be_renewed(
    claimed_job,
    monkeypatch,
):
    lab, _, original, ownership = claimed_job

    state = lease_state(
        lab["engine"],
        original["id"],
    )

    with monkeypatch.context() as patch:
        patch.setattr(
            worker_lease.time,
            "time",
            lambda: state["leaseExpiresAt"],
        )

        assert_rejection(
            lab,
            ownership,
            "WORKER_LEASE_EXPIRED",
        )


def test_backward_clock_rejected(
    claimed_job,
    monkeypatch,
):
    lab, _, original, ownership = claimed_job

    state = lease_state(
        lab["engine"],
        original["id"],
    )

    with monkeypatch.context() as patch:
        patch.setattr(
            worker_lease.time,
            "time",
            lambda: state["heartbeatAt"] - 1,
        )

        assert_rejection(
            lab,
            ownership,
            "WORKER_CLOCK_INVALID",
        )


def test_scope_change_prevents_renewal(claimed_job):
    lab, _, _, ownership = claimed_job

    assert revise(lab).status_code == 200

    assert_rejection(
        lab,
        ownership,
        "SCOPE_CHANGED",
    )


def test_invalidated_approval_prevents_renewal(
    claimed_job,
):
    lab, _, original, ownership = claimed_job

    with Session(lab["engine"]) as db:
        approval = db.get(
            ScopeApproval,
            original["approvalId"],
        )

        approval.status = "invalidated"
        db.commit()

    assert_rejection(
        lab,
        ownership,
        "AUTHORIZATION_INVALID",
    )


def test_expired_authorization_prevents_renewal(
    claimed_job,
):
    lab, _, _, ownership = claimed_job

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        engagement.expires_at = int(time.time()) - 1

        db.commit()

    assert_rejection(
        lab,
        ownership,
        "AUTHORIZATION_EXPIRED",
    )


def test_terminal_job_cannot_renew(claimed_job):
    lab, _, original, ownership = claimed_job

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.status = "completed"
        # Synthetic terminal-state fixture only.
        if job.status == "completed":
            job.evidence_manifest_sha256 = "a" * 64
            job.evidence_artifact_count = 17
            job.coverage_status = "review_required"
        job.finished_at = int(time.time())

        db.commit()

    assert_rejection(
        lab,
        ownership,
        "JOB_NOT_RUNNING",
    )


def test_changed_requester_prevents_renewal(
    claimed_job,
):
    lab, _, original, ownership = claimed_job

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.requested_by_id = lab["users"]["developer"]

        db.commit()

    assert_rejection(
        lab,
        ownership,
        "JOB_IDENTITY_INVALID",
    )


def test_renewal_requires_fresh_session(claimed_job):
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
            renew_worker_lease(
                db,
                ownership,
            )


def test_lease_cannot_exceed_authorization_expiry(
    queued_job,
    monkeypatch,
):
    lab, _, original = queued_job

    now = int(time.time())
    expires = now + 20

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        approval = db.get(
            ScopeApproval,
            original["approvalId"],
        )

        job = db.get(
            AssessmentJob,
            original["id"],
        )

        policy = dict(engagement.scope_policy)

        policy["expiresAt"] = iso_time(expires)

        digest = digest_scope(policy)

        engagement.expires_at = expires
        engagement.scope_policy = policy
        engagement.scope_digest = digest

        approval.scope_digest = digest
        job.scope_digest = digest

        db.commit()

    with monkeypatch.context() as patch:
        patch.setattr(
            worker_lease.time,
            "time",
            lambda: now,
        )

        ownership = claim(
            lab,
            original["id"],
        )

    assert ownership is not None
    assert ownership.lease_expires_at == expires

    with monkeypatch.context() as patch:
        patch.setattr(
            worker_lease.time,
            "time",
            lambda: now + 5,
        )

        result = renew(
            lab,
            ownership,
        )

    assert result.heartbeat_at == now + 5
    assert result.lease_expires_at == expires


def test_heartbeat_database_contention_is_retryable(
    file_job_db,
):
    _, _, engine, database = file_job_db

    job_id = create_file_backed_job(
        file_job_db
    )

    with Session(engine) as db:
        ownership = claim_queued_job(
            db,
            job_id,
            str(uuid4()),
        )

    assert ownership is not None

    before = lease_state(
        engine,
        job_id,
    )

    with closing(
        sqlite3.connect(database)
    ) as blocker:
        blocker.execute("BEGIN IMMEDIATE")

        try:
            with Session(engine) as db:
                with pytest.raises(WorkerQueueBusy):
                    renew_worker_lease(
                        db,
                        ownership,
                    )

        finally:
            blocker.rollback()

    assert lease_state(
        engine,
        job_id,
    ) == before

    with Session(engine) as db:
        result = renew_worker_lease(
            db,
            ownership,
        )

    assert result.job_id == job_id
