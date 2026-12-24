import sqlite3
import time

from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier
from uuid import UUID, uuid4

import pytest

from fastapi import HTTPException
from sqlalchemy import create_engine, event, select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api import assessments as queue_api
from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.user import User
from app.schemas.assessment import CreateAssessmentJobRequest

if __package__:
    from .test_assessment_jobs import (
        lab,
        repository,
        job_lab,
        approved_job_lab,
        submit,
        job_counts,
    )
else:
    from test_assessment_jobs import (
        lab,
        repository,
        job_lab,
        approved_job_lab,
        submit,
        job_counts,
    )


def duplicate_job(existing, status="queued"):
    return AssessmentJob(
        id=str(uuid4()),
        engagement_id=existing.engagement_id,
        snapshot_id=existing.snapshot_id,
        approval_id=existing.approval_id,
        requested_by_id=existing.requested_by_id,
        scope_digest=existing.scope_digest,
        mode=existing.mode,
        status=status,
        created_at=int(time.time()),
        started_at=(
            int(time.time())
            if status == "running" else None
        ),
        finished_at=None,
        failure_code=None,
    )


@pytest.mark.parametrize("status", ["queued", "running"])
def test_database_rejects_second_active_job(
    approved_job_lab,
    status,
):
    lab, _ = approved_job_lab

    response = submit(approved_job_lab)

    assert response.status_code == 201

    job_id = response.json()["data"]["id"]

    with Session(lab["engine"]) as db:
        original = db.get(
            AssessmentJob,
            job_id,
        )

        db.add(duplicate_job(original, status))

        with pytest.raises(IntegrityError) as error:
            db.flush()

        assert (
            "assessment_jobs.engagement_id"
            in str(error.value.orig)
        )

        db.rollback()

    assert job_counts(lab) == (1, 1)


@pytest.mark.parametrize(
    "status",
    [
        "completed",
        "failed",
        "cancelled",
        "blocked",
    ],
)
def test_terminal_job_allows_new_assessment(
    approved_job_lab,
    status,
):
    lab, _ = approved_job_lab

    response = submit(approved_job_lab)

    assert response.status_code == 201

    job_id = response.json()["data"]["id"]

    with Session(lab["engine"]) as db:
        job = db.get(AssessmentJob, job_id)

        job.status = status
        # Synthetic terminal-state fixture only.
        if job.status == "completed":
            job.evidence_manifest_sha256 = "a" * 64
            job.evidence_artifact_count = 17
            job.coverage_status = "review_required"
        job.finished_at = int(time.time())

        if status in ("completed", "failed"):
            job.started_at = job.created_at

        if status in ("failed", "blocked"):
            job.failure_code = "TEST_TERMINAL_STATE"

        db.commit()

    result = submit(approved_job_lab)

    assert result.status_code == 201, result.text
    assert result.json()["data"]["id"] != job_id

    assert job_counts(lab) == (2, 2)


@pytest.fixture(params=["DELETE", "WAL"])
def file_job_db(
    approved_job_lab,
    tmp_path,
    request,
):
    lab, staged = approved_job_lab

    database = tmp_path / (
        f"queue-{request.param.lower()}.sqlite3"
    )

    source = lab["engine"].raw_connection()

    try:
        with closing(
            sqlite3.connect(database)
        ) as destination:
            source.driver_connection.backup(destination)

            selected = destination.execute(
                f"PRAGMA journal_mode={request.param}"
            ).fetchone()[0]

            assert selected.lower() == request.param.lower()

    finally:
        source.close()

    engine = create_engine(
        f"sqlite:///{database}",
        connect_args={
            "check_same_thread": False,
            "timeout": 0.25,
        },
    )

    @event.listens_for(engine, "connect")
    def configure_connection(connection, record):
        cursor = connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    try:
        yield lab, staged, engine, database

    finally:
        engine.dispose()


def call_job(lab, staged, engine):
    payload = CreateAssessmentJobRequest(
        snapshotId=staged["data"]["snapshot_id"],
        expectedScopeDigest=lab["digest"],
        mode="web_source",
    )

    with Session(engine) as db:
        user = db.get(
            User,
            lab["users"]["pentester"],
        )

        try:
            result = queue_api.create_assessment_job(
                engagement_id=UUID(lab["engagement_id"]),
                payload=payload,
                db=db,
                user=user,
            )

        except HTTPException as error:
            return error.status_code, error.headers

        assert result["data"]["status"] == "queued"

        return 201, None


def database_counts(engine):
    with Session(engine) as db:
        active_jobs = db.scalar(
            select(func.count())
            .select_from(AssessmentJob)
            .where(
                AssessmentJob.status.in_([
                    "queued",
                    "running",
                ])
            )
        )

        audit_events = db.scalar(
            select(func.count())
            .select_from(AuditEvent)
            .where(
                AuditEvent.event_type
                == "assessment_job.queued"
            )
        )

        return active_jobs, audit_events


def test_simultaneous_submissions_create_one_job(
    file_job_db,
    monkeypatch,
):
    lab, staged, engine, _ = file_job_db

    barrier = Barrier(2, timeout=10)

    original = queue_api.verify_registered_snapshot

    def synchronized_verify(snapshot):
        verified = original(snapshot)

        barrier.wait()

        return verified

    with monkeypatch.context() as patch:
        patch.setattr(
            queue_api,
            "verify_registered_snapshot",
            synchronized_verify,
        )

        with ThreadPoolExecutor(max_workers=2) as executor:
            futures = [
                executor.submit(
                    call_job,
                    lab,
                    staged,
                    engine,
                )
                for _ in range(2)
            ]

            responses = [
                future.result(timeout=20)
                for future in futures
            ]

    codes = [
        status
        for status, _ in responses
    ]

    assert codes.count(201) == 1
    assert sum(
        code in (409, 503)
        for code in codes
    ) == 1

    assert database_counts(engine) == (1, 1)

    status, _ = call_job(
        lab,
        staged,
        engine,
    )

    assert status == 409


def test_database_lock_returns_retryable_response(
    file_job_db,
):
    lab, staged, engine, database = file_job_db

    with closing(
        sqlite3.connect(database)
    ) as blocker:
        blocker.execute("BEGIN IMMEDIATE")

        try:
            status, headers = call_job(
                lab,
                staged,
                engine,
            )

            assert status == 503
            assert headers["Retry-After"] == "1"

        finally:
            blocker.rollback()

    assert database_counts(engine) == (0, 0)

    status, _ = call_job(
        lab,
        staged,
        engine,
    )

    assert status == 201
    assert database_counts(engine) == (1, 1)


def test_unique_constraint_maps_to_conflict(
    approved_job_lab,
    monkeypatch,
):
    lab, staged = approved_job_lab

    response = submit(approved_job_lab)

    assert response.status_code == 201

    existing_id = response.json()["data"]["id"]

    def conflicting_insert(
        engagement_id,
        payload,
        db,
        user,
    ):
        existing = db.get(
            AssessmentJob,
            existing_id,
        )

        db.add(duplicate_job(existing))
        db.flush()

        raise AssertionError(
            "Database incorrectly accepted duplicate job."
        )

    monkeypatch.setattr(
        queue_api,
        "queue_assessment_job",
        conflicting_insert,
    )

    status, _ = call_job(
        lab,
        staged,
        lab["engine"],
    )

    assert status == 409

    assert job_counts(lab) == (1, 1)
