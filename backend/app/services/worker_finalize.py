import sqlite3
import time

from dataclasses import dataclass

from sqlalchemy import update
from sqlalchemy.exc import OperationalError

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement

from app.services.worker_claim import (
    JobClaim,
    WorkerQueueBusy,
    token_digest,
)

from app.services.worker_lease import (
    LeaseRejected,
    validate_claim_identity,
)


FAILURE_OUTCOMES = {
    "SCANNER_FAILED": "failed",
    "SCANNER_TIMEOUT": "failed",
    "SOURCE_EXTRACTION_FAILED": "failed",
    "EVIDENCE_VERIFICATION_FAILED": "failed",
    "WORKER_ERROR": "failed",

    "SCOPE_CHANGED": "blocked",
    "AUTHORIZATION_EXPIRED": "blocked",
    "AUTHORIZATION_INVALID": "blocked",
    "APPROVAL_CHANGED": "blocked",
    "SNAPSHOT_INTEGRITY_FAILED": "blocked",
    "SNAPSHOT_IDENTITY_CHANGED": "blocked",
    "TOOLCHAIN_VERIFICATION_FAILED": "blocked",
    "WORKER_LEASE_EXPIRED": "blocked",
    "WORKER_CLOCK_INVALID": "blocked",
    "JOB_IDENTITY_INVALID": "blocked",
}


@dataclass(frozen=True, slots=True)
class FinalizedJob:
    job_id: str
    status: str
    failure_code: str
    finished_at: int


def finalize_unsuccessful_job(
    db,
    claim,
    *,
    reason,
    processes_stopped,
):
    """
    Finalize an unsuccessful assessment.

    The trusted supervisor must independently confirm that
    the assessment's subprocesses have stopped before calling
    this function.

    This function does not terminate or inspect subprocesses.
    It cannot mark an assessment completed.
    """

    if db.in_transaction():
        raise ValueError(
            "Worker finalization requires a fresh database session."
        )

    if not isinstance(claim, JobClaim):
        raise TypeError(
            "A valid internal JobClaim is required."
        )

    if processes_stopped is not True:
        raise ValueError(
            "Assessment subprocess termination must be confirmed."
        )

    if (
        not isinstance(reason, str)
        or reason not in FAILURE_OUTCOMES
    ):
        raise ValueError(
            "Unsupported assessment failure reason."
        )

    target_status = FAILURE_OUTCOMES[reason]

    try:
        job = db.get(
            AssessmentJob,
            claim.job_id,
        )

        validate_claim_identity(
            job,
            claim,
        )

        locked = db.execute(
            update(Engagement)
            .where(
                Engagement.id == claim.engagement_id
            )
            .values(
                scope_digest=Engagement.scope_digest
            )
            .execution_options(
                synchronize_session=False
            )
        )

        if locked.rowcount != 1:
            raise LeaseRejected(
                "ENGAGEMENT_NOT_AVAILABLE"
            )

        db.expire_all()

        job = db.get(
            AssessmentJob,
            claim.job_id,
        )

        validate_claim_identity(
            job,
            claim,
        )

        observed_now = int(time.time())

        finished_at = max(
            observed_now,
            job.started_at or 0,
            job.heartbeat_at or 0,
        )

        lease_was_expired = (
            job.lease_expires_at is None
            or job.lease_expires_at <= observed_now
        )

        changed = db.execute(
            update(AssessmentJob)
            .where(
                AssessmentJob.id == claim.job_id,
                AssessmentJob.engagement_id
                == claim.engagement_id,
                AssessmentJob.snapshot_id
                == claim.snapshot_id,
                AssessmentJob.approval_id
                == claim.approval_id,
                AssessmentJob.scope_digest
                == claim.scope_digest,
                AssessmentJob.status == "running",
                AssessmentJob.worker_id
                == claim.worker_id,
                AssessmentJob.claim_token_sha256
                == token_digest(claim.claim_token),
            )
            .values(
                status=target_status,
                finished_at=finished_at,
                failure_code=reason,
                claim_token_sha256=None,
                lease_expires_at=None,
            )
            .execution_options(
                synchronize_session=False
            )
        )

        if changed.rowcount != 1:
            raise LeaseRejected(
                "WORKER_OWNERSHIP_CHANGED"
            )

        db.add(
            AuditEvent(
                event_type=f"assessment_job.{target_status}",
                actor_id=claim.worker_id,
                actor_role="worker",
                engagement_id=claim.engagement_id,
                scope_digest=claim.scope_digest,
                created_at=observed_now,
                details={
                    "jobId": claim.job_id,
                    "workerId": claim.worker_id,
                    "approvalId": claim.approval_id,
                    "snapshotId": claim.snapshot_id,
                    "previousStatus": "running",
                    "status": target_status,
                    "reason": reason,
                    "processStopConfirmed": True,
                    "leaseWasExpired": lease_was_expired,
                },
            )
        )

        result = FinalizedJob(
            job_id=claim.job_id,
            status=target_status,
            failure_code=reason,
            finished_at=finished_at,
        )

        db.commit()

        return result

    except OperationalError as error:
        db.rollback()

        code = getattr(
            error.orig,
            "sqlite_errorcode",
            None,
        )

        if (
            isinstance(code, int)
            and (code & 0xFF) in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            )
        ):
            raise WorkerQueueBusy(
                "Worker finalization temporarily busy."
            ) from None

        raise

    except Exception:
        db.rollback()
        raise
