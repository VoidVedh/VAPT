from dataclasses import dataclass

from sqlalchemy import select

from app.models.assessment_job import AssessmentJob

from app.services.worker_claim import (
    claim_queued_job,
    WorkerQueueBusy,
)
from app.services.worker_process_guard import (
    current_process_guard,
)
from app.services.worker_lease import LeaseRejected

from app.services.scanner_process import (
    ScannerTimeout,
    ScannerProcessLeak,
    ProcessStopUnconfirmed,
)

from app.services.assessment_orchestrator import (
    AssessmentExecutionError,
    execute_source_assessment,
)
from app.services.assessment_evidence import (
    EvidenceError,
    seal_assessment_evidence,
)
from app.services.worker_complete import (
    CompletionRejected,
    finalize_successful_job,
)
from app.services.worker_finalize import (
    FAILURE_OUTCOMES,
    finalize_unsuccessful_job,
)
from app.services.finding_ingestion import (
    ingest_completed_findings,
)


class WorkerSupervisorRejected(Exception):
    pass


@dataclass(frozen=True, slots=True)
class WorkerRunResult:
    outcome: str
    job_id: str | None = None
    job_status: str | None = None
    failure_code: str | None = None
    candidate_count: int | None = None
    error_type: str | None = None


def next_queued_job(session_factory):
    with session_factory() as db:
        return db.scalar(
            select(AssessmentJob.id)
            .where(
                AssessmentJob.status == "queued",
                AssessmentJob.mode == "web_source",
            )
            .order_by(
                AssessmentJob.created_at,
                AssessmentJob.id,
            )
            .limit(1)
        )


def failure_reason(error):
    if isinstance(error, LeaseRejected):
        if error.reason in FAILURE_OUTCOMES:
            return error.reason

    if isinstance(error, ScannerTimeout):
        return "SCANNER_TIMEOUT"

    if isinstance(error, (
        ScannerProcessLeak,
        ProcessStopUnconfirmed,
        AssessmentExecutionError,
    )):
        return "SCANNER_FAILED"

    if isinstance(error, (
        EvidenceError,
        CompletionRejected,
    )):
        return "EVIDENCE_VERIFICATION_FAILED"

    return "WORKER_ERROR"


def require_clean_processes(guard):
    if guard.is_quiescent():
        return

    guard.terminate_and_confirm()

    # Cleanup was possible, but the assessment must
    # not be reported as successfully executed.
    raise ScannerProcessLeak(
        "Unexpected surviving worker child detected."
    )


def finalize_failed_execution(
    session_factory,
    claim,
    guard,
    error,
):
    try:
        guard.terminate_and_confirm()

        if not guard.is_quiescent():
            raise WorkerSupervisorRejected(
                "Subprocess cleanup unconfirmed."
            )

    except (Exception, KeyboardInterrupt) as cleanup_error:
        return WorkerRunResult(
            outcome="halted",
            job_id=claim.job_id,
            failure_code="PROCESS_STOP_UNCONFIRMED",
            error_type=type(cleanup_error).__name__,
        )

    reason = failure_reason(error)

    try:
        with session_factory() as db:
            final = finalize_unsuccessful_job(
                db,
                claim,
                reason=reason,
                processes_stopped=True,
            )

    except (Exception, KeyboardInterrupt) as finalize_error:
        return WorkerRunResult(
            outcome="halted",
            job_id=claim.job_id,
            failure_code="FINALIZATION_UNCONFIRMED",
            error_type=type(finalize_error).__name__,
        )

    return WorkerRunResult(
        outcome=final.status,
        job_id=final.job_id,
        job_status=final.status,
        failure_code=final.failure_code,
        error_type=type(error).__name__,
    )


def run_one_job(
    session_factory,
    *,
    worker_id,
    database_snapshot_id,
    job_id=None,
):
    guard = current_process_guard()

    if guard is None:
        raise WorkerSupervisorRejected(
            "Dedicated worker process guard required."
        )

    if not guard.is_quiescent():
        raise WorkerSupervisorRejected(
            "Worker is not ready for another assessment."
        )

    target = (
        str(job_id)
        if job_id is not None
        else next_queued_job(session_factory)
    )

    if target is None:
        return WorkerRunResult(outcome="idle")

    try:
        with session_factory() as db:
            claim = claim_queued_job(
                db,
                target,
                str(worker_id),
            )

    except WorkerQueueBusy:
        return WorkerRunResult(
            outcome="queue_busy",
            job_id=target,
        )

    if claim is None:
        return WorkerRunResult(
            outcome="not_claimed",
            job_id=target,
        )

    try:
        execution = execute_source_assessment(
            session_factory,
            claim,
            database_snapshot_id=database_snapshot_id,
        )

        require_clean_processes(guard)

        sealed = seal_assessment_evidence(
            session_factory,
            claim,
            execution,
        )

        require_clean_processes(guard)

        with session_factory() as db:
            completed = finalize_successful_job(
                db,
                claim,
                sealed=sealed,
                processes_stopped=True,
            )

    except (Exception, KeyboardInterrupt) as error:
        return finalize_failed_execution(
            session_factory,
            claim,
            guard,
            error,
        )

    # Findings ingestion occurs after assessment completion.
    # Ingestion failure must not invalidate sealed evidence.
    try:
        with session_factory() as db:
            receipt = ingest_completed_findings(
                db,
                completed.job_id,
            )

    except (Exception, KeyboardInterrupt) as error:
        return WorkerRunResult(
            outcome="completed_import_pending",
            job_id=completed.job_id,
            job_status="completed",
            failure_code="FINDING_IMPORT_PENDING",
            error_type=type(error).__name__,
        )

    return WorkerRunResult(
        outcome="completed",
        job_id=completed.job_id,
        job_status="completed",
        candidate_count=receipt.candidate_count,
    )
