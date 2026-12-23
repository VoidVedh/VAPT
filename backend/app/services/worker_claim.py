import hashlib
import secrets
import sqlite3
import time

from dataclasses import dataclass, field
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.exc import OperationalError

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement

from app.services.assessment_authorization import (
    authorized_source_context,
)

from app.services.snapshot_binding import (
    SnapshotBindingError,
    verify_registered_snapshot,
)


LEASE_SECONDS = 60


class WorkerQueueBusy(Exception):
    """Temporary database contention during job claiming."""


@dataclass(frozen=True, slots=True)
class JobClaim:
    job_id: str
    engagement_id: str
    snapshot_id: str
    approval_id: str
    scope_digest: str
    worker_id: str
    lease_expires_at: int

    claim_token: str = field(repr=False)


def token_digest(token):
    return hashlib.sha256(
        token.encode("utf-8")
    ).hexdigest()


def block_queued_job(
    db,
    job,
    worker_id,
    reason,
):
    now = int(time.time())

    changed = db.execute(
        update(AssessmentJob)
        .where(
            AssessmentJob.id == job.id,
            AssessmentJob.engagement_id == job.engagement_id,
            AssessmentJob.scope_digest == job.scope_digest,
            AssessmentJob.status == "queued",
        )
        .values(
            status="blocked",
            finished_at=now,
            failure_code=reason,
        )
        .execution_options(
            synchronize_session=False
        )
    )

    if changed.rowcount != 1:
        db.rollback()
        return None

    db.add(
        AuditEvent(
            event_type="assessment_job.blocked",
            actor_id=worker_id,
            actor_role="worker",
            engagement_id=job.engagement_id,
            scope_digest=job.scope_digest,
            created_at=now,
            details={
                "jobId": job.id,
                "approvalId": job.approval_id,
                "snapshotId": job.snapshot_id,
                "previousStatus": "queued",
                "status": "blocked",
                "reason": reason,
            },
        )
    )

    db.commit()

    return None


def claim_queued_job(db, job_id, worker_id):
    """
    Claim an authorized queued job using a dedicated session.

    Returns an internal JobClaim or None.

    This function does not execute scanners.
    """

    if db.in_transaction():
        raise ValueError(
            "Worker claim requires a fresh database session."
        )

    job_id = str(UUID(str(job_id)))
    worker_id = str(UUID(str(worker_id)))

    try:
        job = db.get(
            AssessmentJob,
            job_id,
        )

        if job is None or job.status != "queued":
            db.rollback()
            return None

        engagement_id = job.engagement_id

        # Lock the engagement before changing the job.
        # Scope revisions also modify this engagement row.
        locked = db.execute(
            update(Engagement)
            .where(
                Engagement.id == engagement_id
            )
            .values(
                scope_digest=Engagement.scope_digest
            )
            .execution_options(
                synchronize_session=False
            )
        )

        if locked.rowcount != 1:
            db.rollback()
            return None

        db.expire_all()

        job = db.get(
            AssessmentJob,
            job_id,
        )

        engagement = db.get(
            Engagement,
            engagement_id,
        )

        if (
            job is None
            or engagement is None
            or job.status != "queued"
            or job.engagement_id != engagement.id
        ):
            db.rollback()
            return None

        if job.scope_digest != engagement.scope_digest:
            return block_queued_job(
                db,
                job,
                worker_id,
                "SCOPE_CHANGED",
            )

        if engagement.expires_at <= int(time.time()):
            return block_queued_job(
                db,
                job,
                worker_id,
                "AUTHORIZATION_EXPIRED",
            )

        if (
            job.mode != "web_source"
            or job.requested_by_id
            != engagement.lead_pentester_id
            or job.started_at is not None
            or job.finished_at is not None
            or job.failure_code is not None
            or job.worker_id is not None
            or job.claim_token_sha256 is not None
            or job.heartbeat_at is not None
            or job.lease_expires_at is not None
        ):
            return block_queued_job(
                db,
                job,
                worker_id,
                "JOB_IDENTITY_INVALID",
            )

        try:
            approval, snapshot = authorized_source_context(
                db,
                engagement,
                job.snapshot_id,
            )

        except HTTPException:
            return block_queued_job(
                db,
                job,
                worker_id,
                "AUTHORIZATION_INVALID",
            )

        if approval.id != job.approval_id:
            return block_queued_job(
                db,
                job,
                worker_id,
                "APPROVAL_CHANGED",
            )

        try:
            verified_identity = (
                verify_registered_snapshot(snapshot)
            )

        except SnapshotBindingError:
            return block_queued_job(
                db,
                job,
                worker_id,
                "SNAPSHOT_INTEGRITY_FAILED",
            )

        if (
            verified_identity
            != engagement.scope_policy.get("sourceSnapshot")
        ):
            return block_queued_job(
                db,
                job,
                worker_id,
                "SNAPSHOT_IDENTITY_CHANGED",
            )

        now = int(time.time())

        if engagement.expires_at <= now:
            return block_queued_job(
                db,
                job,
                worker_id,
                "AUTHORIZATION_EXPIRED",
            )

        claim_token = secrets.token_urlsafe(32)

        lease_expires_at = min(
            now + LEASE_SECONDS,
            engagement.expires_at,
        )

        changed = db.execute(
            update(AssessmentJob)
            .where(
                AssessmentJob.id == job.id,
                AssessmentJob.engagement_id == engagement.id,
                AssessmentJob.scope_digest == job.scope_digest,
                AssessmentJob.snapshot_id == job.snapshot_id,
                AssessmentJob.approval_id == job.approval_id,
                AssessmentJob.status == "queued",
                AssessmentJob.worker_id.is_(None),
                AssessmentJob.claim_token_sha256.is_(None),
            )
            .values(
                status="running",
                started_at=now,
                worker_id=worker_id,
                claim_token_sha256=token_digest(claim_token),
                heartbeat_at=now,
                lease_expires_at=lease_expires_at,
            )
            .execution_options(
                synchronize_session=False
            )
        )

        if changed.rowcount != 1:
            db.rollback()
            return None

        claim = JobClaim(
            job_id=job.id,
            engagement_id=job.engagement_id,
            snapshot_id=job.snapshot_id,
            approval_id=job.approval_id,
            scope_digest=job.scope_digest,
            worker_id=worker_id,
            lease_expires_at=lease_expires_at,
            claim_token=claim_token,
        )

        db.add(
            AuditEvent(
                event_type="assessment_job.claimed",
                actor_id=worker_id,
                actor_role="worker",
                engagement_id=claim.engagement_id,
                scope_digest=claim.scope_digest,
                created_at=now,
                details={
                    "jobId": claim.job_id,
                    "workerId": claim.worker_id,
                    "snapshotId": claim.snapshot_id,
                    "approvalId": claim.approval_id,
                    "previousStatus": "queued",
                    "status": "running",
                    "leaseExpiresAt": lease_expires_at,
                },
            )
        )

        db.commit()

        return claim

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
                "Assessment queue is temporarily busy."
            ) from None

        raise

    except Exception:
        db.rollback()
        raise
