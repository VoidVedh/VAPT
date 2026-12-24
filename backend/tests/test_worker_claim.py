import json
import sqlite3
import time

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier
from uuid import uuid4

import pytest

from sqlalchemy import event, select, func
from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement, ScopeApproval

from app.services.worker_claim import (
    claim_queued_job,
    token_digest,
    WorkerQueueBusy,
    LEASE_SECONDS,
)

if __package__:
    from .test_assessment_jobs import (
        lab, repository, job_lab, approved_job_lab,
        job_url, revise,
    )
    from .test_job_cancellation import queued_job
    from .test_snapshot_binding import tamper_archive
    from .test_queue_concurrency import (
        file_job_db,
        call_job,
    )
else:
    from test_assessment_jobs import (
        lab, repository, job_lab, approved_job_lab,
        job_url, revise,
    )
    from test_job_cancellation import queued_job
    from test_snapshot_binding import tamper_archive
    from test_queue_concurrency import (
        file_job_db,
        call_job,
    )


def claim(lab, job_id, worker_id=None):
    with Session(lab["engine"]) as db:
        return claim_queued_job(
            db,
            job_id,
            worker_id or str(uuid4()),
        )


def claimed_events(lab):
    with Session(lab["engine"]) as db:
        return db.scalars(
            select(AuditEvent).where(
                AuditEvent.event_type
                == "assessment_job.claimed"
            )
        ).all()


def assert_blocked(lab, job_id, reason):
    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            job_id,
        )

        assert job.status == "blocked"
        assert job.failure_code == reason
        assert job.finished_at is not None
        assert job.worker_id is None
        assert job.claim_token_sha256 is None

    assert claimed_events(lab) == []


def test_claim_records_exclusive_ownership(queued_job):
    lab, _, original = queued_job

    worker_id = str(uuid4())

    ownership = claim(
        lab,
        original["id"],
        worker_id,
    )

    assert ownership is not None
    assert ownership.job_id == original["id"]
    assert ownership.worker_id == worker_id

    assert ownership.claim_token

    assert (
        ownership.claim_token
        not in repr(ownership)
    )

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        assert job.status == "running"
        assert job.worker_id == worker_id
        assert job.started_at is not None
        assert job.heartbeat_at == job.started_at

        assert job.claim_token_sha256 == token_digest(
            ownership.claim_token
        )

        assert job.lease_expires_at <= (
            job.started_at + LEASE_SECONDS
        )

        assert job.lease_expires_at == ownership.lease_expires_at

        stored_digest = job.claim_token_sha256

    events = claimed_events(lab)

    assert len(events) == 1

    audit = events[0]

    assert audit.actor_id == worker_id
    assert audit.actor_role == "worker"
    assert audit.details["jobId"] == original["id"]

    assert ownership.claim_token not in json.dumps(
        audit.details
    )

    assert stored_digest not in json.dumps(
        audit.details
    )

    response = lab["client"].get(
        f"{job_url(lab)}/{original['id']}",
        headers={"X-Test-Actor": "pentester"},
    )

    assert response.status_code == 200
    assert ownership.claim_token not in response.text
    assert stored_digest not in response.text


def test_expired_lease_does_not_allow_reclaim(
    queued_job,
):
    lab, _, original = queued_job

    first = claim(lab, original["id"])

    assert first is not None

    assert claim(lab, original["id"]) is None

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.lease_expires_at = int(time.time()) - 1

        db.commit()

    assert claim(lab, original["id"]) is None

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        assert job.status == "running"
        assert job.worker_id == first.worker_id

    assert len(claimed_events(lab)) == 1


def test_unknown_job_cannot_be_claimed(queued_job):
    lab, _, _ = queued_job

    assert claim(lab, str(uuid4())) is None
    assert claimed_events(lab) == []


@pytest.mark.parametrize(
    "status",
    ["completed", "failed", "cancelled", "blocked"],
)
def test_terminal_jobs_cannot_be_claimed(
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

        db.commit()

    assert claim(lab, original["id"]) is None

    with Session(lab["engine"]) as db:
        assert db.get(
            AssessmentJob,
            original["id"],
        ).status == status

    assert claimed_events(lab) == []


def test_stale_job_digest_is_blocked(queued_job):
    lab, _, original = queued_job

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.scope_digest = "0" * 64
        db.commit()

    assert claim(lab, original["id"]) is None

    assert_blocked(
        lab,
        original["id"],
        "SCOPE_CHANGED",
    )


def test_expired_authorization_blocks_claim(queued_job):
    lab, _, original = queued_job

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            lab["engagement_id"],
        )

        engagement.expires_at = int(time.time()) - 1
        db.commit()

    assert claim(lab, original["id"]) is None

    assert_blocked(
        lab,
        original["id"],
        "AUTHORIZATION_EXPIRED",
    )


def test_modified_snapshot_blocks_claim(queued_job):
    lab, staged, original = queued_job

    tamper_archive(staged)

    assert claim(lab, original["id"]) is None

    assert_blocked(
        lab,
        original["id"],
        "SNAPSHOT_INTEGRITY_FAILED",
    )


def test_invalidated_approval_blocks_claim(queued_job):
    lab, _, original = queued_job

    with Session(lab["engine"]) as db:
        approval = db.get(
            ScopeApproval,
            original["approvalId"],
        )

        approval.status = "invalidated"
        db.commit()

    assert claim(lab, original["id"]) is None

    assert_blocked(
        lab,
        original["id"],
        "AUTHORIZATION_INVALID",
    )


def test_changed_approval_identity_blocks_claim(
    queued_job,
):
    lab, _, original = queued_job

    with Session(lab["engine"]) as db:
        older = db.scalar(
            select(ScopeApproval)
            .where(
                ScopeApproval.engagement_id
                == lab["engagement_id"],
                ScopeApproval.id != original["approvalId"],
            )
            .limit(1)
        )

        assert older is not None

        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.approval_id = older.id

        db.commit()

    assert claim(lab, original["id"]) is None

    assert_blocked(
        lab,
        original["id"],
        "APPROVAL_CHANGED",
    )


def test_incorrect_requester_blocks_claim(queued_job):
    lab, _, original = queued_job

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.requested_by_id = lab["users"]["developer"]

        db.commit()

    assert claim(lab, original["id"]) is None

    assert_blocked(
        lab,
        original["id"],
        "JOB_IDENTITY_INVALID",
    )


def test_scope_revision_prevents_claim(queued_job):
    lab, _, original = queued_job

    assert revise(lab).status_code == 200

    assert claim(lab, original["id"]) is None

    assert_blocked(
        lab,
        original["id"],
        "SCOPE_CHANGED",
    )


def test_claim_audit_failure_rolls_back(queued_job):
    lab, _, original = queued_job

    def fail_after_flush(session, context):
        if session.get_bind() is not lab["engine"]:
            return

        if any(
            isinstance(obj, AuditEvent)
            and obj.event_type == "assessment_job.claimed"
            for obj in session.new
        ):
            status = session.connection().execute(
                select(AssessmentJob.status).where(
                    AssessmentJob.id == original["id"]
                )
            ).scalar_one()

            assert status == "running"

            raise RuntimeError(
                "Simulated worker claim audit failure"
            )

    event.listen(
        Session,
        "after_flush",
        fail_after_flush,
    )

    try:
        with pytest.raises(
            RuntimeError,
            match="Simulated worker claim audit failure",
        ):
            claim(lab, original["id"])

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
        assert job.worker_id is None
        assert job.claim_token_sha256 is None
        assert job.started_at is None

    assert claimed_events(lab) == []

    assert claim(lab, original["id"]) is not None


def test_claim_requires_fresh_session(queued_job):
    lab, _, original = queued_job

    with Session(lab["engine"]) as db:
        db.get(AssessmentJob, original["id"])

        with pytest.raises(
            ValueError,
            match="fresh database session",
        ):
            claim_queued_job(
                db,
                original["id"],
                str(uuid4()),
            )

    assert claimed_events(lab) == []


def create_file_backed_job(file_job_db):
    lab, staged, engine, _ = file_job_db

    status, _ = call_job(
        lab,
        staged,
        engine,
    )

    assert status == 201

    with Session(engine) as db:
        return db.scalars(
            select(AssessmentJob.id).where(
                AssessmentJob.engagement_id
                == lab["engagement_id"],
                AssessmentJob.status == "queued",
            )
        ).one()


def test_simultaneous_workers_claim_only_once(
    file_job_db,
):
    _, _, engine, _ = file_job_db

    job_id = create_file_backed_job(file_job_db)

    barrier = Barrier(2, timeout=10)

    def compete():
        worker_id = str(uuid4())

        barrier.wait()

        with Session(engine) as db:
            try:
                return claim_queued_job(
                    db,
                    job_id,
                    worker_id,
                )

            except WorkerQueueBusy:
                return None

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(compete)
            for _ in range(2)
        ]

        results = [
            future.result(timeout=20)
            for future in futures
        ]

    winners = [
        result
        for result in results
        if result is not None
    ]

    assert len(winners) == 1

    winner = winners[0]

    with Session(engine) as db:
        job = db.get(AssessmentJob, job_id)

        assert job.status == "running"
        assert job.worker_id == winner.worker_id

        count = db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(
                AuditEvent.event_type
                == "assessment_job.claimed"
            )
        )

        assert count == 1

    with Session(engine) as db:
        assert claim_queued_job(
            db,
            job_id,
            str(uuid4()),
        ) is None


def test_worker_lock_contention_is_retryable(
    file_job_db,
):
    _, _, engine, database = file_job_db

    job_id = create_file_backed_job(file_job_db)

    with closing(
        sqlite3.connect(database)
    ) as blocker:
        blocker.execute("BEGIN IMMEDIATE")

        try:
            with Session(engine) as db:
                with pytest.raises(WorkerQueueBusy):
                    claim_queued_job(
                        db,
                        job_id,
                        str(uuid4()),
                    )

        finally:
            blocker.rollback()

    with Session(engine) as db:
        job = db.get(AssessmentJob, job_id)

        assert job.status == "queued"
        assert job.worker_id is None

    with Session(engine) as db:
        assert claim_queued_job(
            db,
            job_id,
            str(uuid4()),
        ) is not None
