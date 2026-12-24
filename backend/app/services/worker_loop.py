import time

from dataclasses import dataclass

from sqlalchemy import or_, select

from app.models.assessment_job import AssessmentJob

from app.services.worker_supervisor import (
    next_queued_job,
    run_one_job,
)
from app.services.trivy_adapter import verify_trivy_database


@dataclass(frozen=True, slots=True)
class InterruptedJob:
    job_id: str
    engagement_id: str
    worker_id: str | None
    heartbeat_at: int | None
    lease_expires_at: int | None


@dataclass(frozen=True, slots=True)
class WorkerLoopResult:
    status: str
    jobs_processed: int
    reason: str | None = None
    interrupted_job_ids: tuple[str, ...] = ()


def inspect_interrupted_jobs(session_factory):
    now = int(time.time())

    with session_factory() as db:
        rows = db.scalars(
            select(AssessmentJob)
            .where(
                AssessmentJob.status == "running",
                or_(
                    AssessmentJob.lease_expires_at.is_(None),
                    AssessmentJob.lease_expires_at <= now,
                    AssessmentJob.heartbeat_at.is_(None),
                    AssessmentJob.heartbeat_at > now,
                    AssessmentJob.worker_id.is_(None),
                    AssessmentJob.claim_token_sha256.is_(None),
                ),
            )
            .order_by(AssessmentJob.created_at)
            .limit(100)
        ).all()

        return tuple(
            InterruptedJob(
                job_id=row.id,
                engagement_id=row.engagement_id,
                worker_id=row.worker_id,
                heartbeat_at=row.heartbeat_at,
                lease_expires_at=row.lease_expires_at,
            )
            for row in rows
        )


def wait_for_poll(seconds, stop_requested):
    deadline = time.monotonic() + seconds

    while not stop_requested():
        remaining = deadline - time.monotonic()

        if remaining <= 0:
            return

        time.sleep(min(0.2, remaining))


def run_worker_loop(
    session_factory,
    *,
    worker_id,
    database_snapshot_id,
    stop_requested,
    on_result,
    poll_seconds=2,
    max_jobs=None,
):
    if not 0.2 <= poll_seconds <= 60:
        raise ValueError("Invalid worker polling interval.")

    if max_jobs is not None and max_jobs < 1:
        raise ValueError("Invalid worker job limit.")

    processed = 0

    while not stop_requested():
        interrupted = inspect_interrupted_jobs(
            session_factory
        )

        if interrupted:
            return WorkerLoopResult(
                status="intervention_required",
                jobs_processed=processed,
                reason="EXPIRED_OR_INVALID_WORKER_LEASE",
                interrupted_job_ids=tuple(
                    job.job_id for job in interrupted
                ),
            )

        target = next_queued_job(session_factory)

        if target is None:
            wait_for_poll(
                poll_seconds, stop_requested
            )
            continue

        # Verify database availability before claiming a job.
        try:
            verify_trivy_database(database_snapshot_id)

        except Exception:
            return WorkerLoopResult(
                status="halted",
                jobs_processed=processed,
                reason="DATABASE_SNAPSHOT_NOT_READY",
            )

        if stop_requested():
            break

        result = run_one_job(
            session_factory,
            worker_id=worker_id,
            database_snapshot_id=database_snapshot_id,
            job_id=target,
        )

        on_result(result)

        if result.outcome in {
            "completed",
            "failed",
            "blocked",
            "completed_import_pending",
        }:
            processed += 1

        if result.outcome in {
            "halted",
            "completed_import_pending",
        }:
            return WorkerLoopResult(
                status="halted",
                jobs_processed=processed,
                reason=result.failure_code,
            )

        if result.outcome not in {
            "completed",
            "failed",
            "blocked",
            "queue_busy",
            "not_claimed",
            "idle",
        }:
            return WorkerLoopResult(
                status="halted",
                jobs_processed=processed,
                reason="UNKNOWN_WORKER_OUTCOME",
            )

        if max_jobs is not None and processed >= max_jobs:
            return WorkerLoopResult(
                status="bounded",
                jobs_processed=processed,
            )

        wait_for_poll(
            poll_seconds,
            stop_requested,
        )

    return WorkerLoopResult(
        status="drained",
        jobs_processed=processed,
    )
