import hmac
import re
import sqlite3
import time

from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.exc import OperationalError

from app.models.assessment_job import AssessmentJob
from app.models.engagement import Engagement

from app.services.assessment_authorization import (
    authorized_source_context,
)

from app.services.worker_claim import (
    JobClaim,
    WorkerQueueBusy,
    LEASE_SECONDS,
    token_digest,
)


class LeaseRejected(Exception):
    """Worker ownership or authorization is no longer valid."""

    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True, slots=True)
class LeaseRenewal:
    job_id: str
    heartbeat_at: int
    lease_expires_at: int


def validate_claim_identity(job, claim):
    if job is None or job.status != "running":
        raise LeaseRejected(
            "JOB_NOT_RUNNING"
        )

    if (
        job.id != claim.job_id
        or job.worker_id != claim.worker_id
        or job.engagement_id != claim.engagement_id
        or job.snapshot_id != claim.snapshot_id
        or job.approval_id != claim.approval_id
        or job.scope_digest != claim.scope_digest
    ):
        raise LeaseRejected(
            "WORKER_OWNERSHIP_MISMATCH"
        )

    stored_digest = job.claim_token_sha256

    if (
        not isinstance(stored_digest, str)
        or not re.fullmatch(
            r"[a-f0-9]{64}",
            stored_digest,
        )
        or not isinstance(claim.claim_token, str)
        or not hmac.compare_digest(
            stored_digest,
            token_digest(claim.claim_token),
        )
    ):
        raise LeaseRejected(
            "WORKER_TOKEN_INVALID"
        )

def validate_ownership(job, claim, now):
    validate_claim_identity(job, claim)

    if (
        type(job.lease_expires_at) is not int
        or job.lease_expires_at <= now
    ):
        raise LeaseRejected(
            "WORKER_LEASE_EXPIRED"
        )

    if (
        type(job.heartbeat_at) is not int
        or now < job.heartbeat_at
    ):
        raise LeaseRejected(
            "WORKER_CLOCK_INVALID"
        )


def renew_worker_lease(db, claim):
    """
    Renew ownership of a running assessment.

    Does not execute, restart or terminate scanner processes.

    Requires a fresh, dedicated database session.
    """

    if db.in_transaction():
        raise ValueError(
            "Lease renewal requires a fresh database session."
        )

    if not isinstance(claim, JobClaim):
        raise TypeError(
            "A valid internal JobClaim is required."
        )

    try:
        now = int(time.time())

        job = db.get(
            AssessmentJob,
            claim.job_id,
        )

        validate_ownership(
            job,
            claim,
            now,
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

        engagement = db.get(
            Engagement,
            claim.engagement_id,
        )

        now = int(time.time())

        validate_ownership(
            job,
            claim,
            now,
        )

        if engagement is None:
            raise LeaseRejected(
                "ENGAGEMENT_NOT_AVAILABLE"
            )

        if engagement.scope_digest != claim.scope_digest:
            raise LeaseRejected(
                "SCOPE_CHANGED"
            )

        if engagement.expires_at <= now:
            raise LeaseRejected(
                "AUTHORIZATION_EXPIRED"
            )

        if (
            job.mode != "web_source"
            or job.requested_by_id
            != engagement.lead_pentester_id
        ):
            raise LeaseRejected(
                "JOB_IDENTITY_INVALID"
            )

        try:
            approval, snapshot = authorized_source_context(
                db,
                engagement,
                claim.snapshot_id,
            )

        except HTTPException:
            raise LeaseRejected(
                "AUTHORIZATION_INVALID"
            ) from None

        if approval.id != claim.approval_id:
            raise LeaseRejected(
                "APPROVAL_CHANGED"
            )

        now = int(time.time())

        validate_ownership(
            job,
            claim,
            now,
        )

        if engagement.expires_at <= now:
            raise LeaseRejected(
                "AUTHORIZATION_EXPIRED"
            )

        renewed_until = min(
            now + LEASE_SECONDS,
            engagement.expires_at,
        )

        changed = db.execute(
            update(AssessmentJob)
            .where(
                AssessmentJob.id == claim.job_id,
                AssessmentJob.engagement_id == claim.engagement_id,
                AssessmentJob.snapshot_id == claim.snapshot_id,
                AssessmentJob.approval_id == claim.approval_id,
                AssessmentJob.scope_digest == claim.scope_digest,
                AssessmentJob.status == "running",
                AssessmentJob.worker_id == claim.worker_id,
                AssessmentJob.claim_token_sha256
                == token_digest(claim.claim_token),
                AssessmentJob.heartbeat_at == job.heartbeat_at,
                AssessmentJob.lease_expires_at
                == job.lease_expires_at,
                AssessmentJob.lease_expires_at > now,
            )
            .values(
                heartbeat_at=now,
                lease_expires_at=renewed_until,
            )
            .execution_options(
                synchronize_session=False
            )
        )

        if changed.rowcount != 1:
            raise LeaseRejected(
                "WORKER_OWNERSHIP_CHANGED"
            )

        result = LeaseRenewal(
            job_id=claim.job_id,
            heartbeat_at=now,
            lease_expires_at=renewed_until,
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
                "Worker lease renewal temporarily busy."
            ) from None

        raise

    except Exception:
        db.rollback()
        raise
