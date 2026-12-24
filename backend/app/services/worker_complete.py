import sqlite3
import time

from dataclasses import dataclass

from fastapi import HTTPException
from sqlalchemy import update
from sqlalchemy.exc import OperationalError

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement

from app.services import snapshot_storage as storage

from app.services.assessment_authorization import (
    authorized_source_context,
)

from app.services.assessment_evidence import (
    SealedEvidence,
    EvidenceError,
    MANIFEST_FILE,
    verify_assessment_manifest,
)

from app.services.assessment_orchestrator import (
    AssessmentExecutionError,
)

from app.services.opengrep_adapter import (
    OpengrepExecutionError,
)

from app.services.worker_claim import (
    JobClaim,
    WorkerQueueBusy,
    token_digest,
)

from app.services.worker_lease import (
    LeaseRejected,
    validate_ownership,
)


class CompletionRejected(Exception):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True, slots=True)
class CompletedJob:
    job_id: str
    status: str
    evidence_manifest_sha256: str
    evidence_artifact_count: int
    coverage_status: str
    finished_at: int


def finalize_successful_job(
    db,
    claim,
    *,
    sealed,
    processes_stopped,
):
    """
    Complete an authorized source assessment.

    The supervisor must confirm process termination.

    Evidence verification, authorization checking, job
    completion and audit logging are required together.
    """

    if db.in_transaction():
        raise ValueError(
            "Completion requires a fresh database session."
        )

    if not isinstance(claim, JobClaim):
        raise TypeError("Valid internal JobClaim required.")

    if not isinstance(sealed, SealedEvidence):
        raise TypeError("Verified evidence reference required.")

    if processes_stopped is not True:
        raise ValueError(
            "Scanner process termination must be confirmed."
        )

    workspace = (
        storage.DATA_ROOT
        / "assessment-workspaces"
        / claim.job_id
    )

    if sealed.manifest_file != workspace / MANIFEST_FILE:
        raise CompletionRejected(
            "EVIDENCE_IDENTITY_INVALID"
        )

    try:
        job = db.get(AssessmentJob, claim.job_id)

        validate_ownership(
            job, claim, int(time.time())
        )

        # Use the same engagement lock as lease renewal.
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
            AssessmentJob, claim.job_id
        )

        engagement = db.get(
            Engagement, claim.engagement_id
        )

        now = int(time.time())

        validate_ownership(job, claim, now)

        if engagement is None:
            raise LeaseRejected(
                "ENGAGEMENT_NOT_AVAILABLE"
            )

        if engagement.scope_digest != claim.scope_digest:
            raise LeaseRejected("SCOPE_CHANGED")

        if engagement.expires_at <= now:
            raise LeaseRejected(
                "AUTHORIZATION_EXPIRED"
            )

        if (
            job.mode != "web_source"
            or job.requested_by_id
            != engagement.lead_pentester_id
            or job.finished_at is not None
        ):
            raise LeaseRejected("JOB_IDENTITY_INVALID")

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
            raise LeaseRejected("APPROVAL_CHANGED")

        try:
            manifest = verify_assessment_manifest(
                workspace,
                sealed.manifest_sha256,
            )

        except (
            EvidenceError,
            AssessmentExecutionError,
            OpengrepExecutionError,
            OSError,
            ValueError,
            TypeError,
            KeyError,
            AttributeError,
        ):
            raise CompletionRejected(
                "EVIDENCE_VERIFICATION_FAILED"
            ) from None

        if (
            manifest["job_id"] != claim.job_id
            or manifest["engagement_id"] != claim.engagement_id
            or manifest["snapshot_id"] != claim.snapshot_id
            or manifest["approval_id"] != claim.approval_id
            or manifest["worker_id"] != claim.worker_id
            or manifest["scope_digest"] != claim.scope_digest
            or manifest["git_commit"] != snapshot.git_commit
            or manifest["archive_sha256"] != snapshot.archive_sha256
        ):
            raise CompletionRejected(
                "EVIDENCE_IDENTITY_INVALID"
            )

        artifact_count = len(manifest["artifacts"])

        coverage_status = manifest["coverage_status"]

        if (
            artifact_count != sealed.artifact_count
            or coverage_status not in (
                "partial",
                "review_required",
            )
        ):
            raise CompletionRejected(
                "EVIDENCE_SUMMARY_INVALID"
            )

        # Authorization may expire while evidence is verified.
        now = int(time.time())

        validate_ownership(job, claim, now)

        if engagement.expires_at <= now:
            raise LeaseRejected(
                "AUTHORIZATION_EXPIRED"
            )

        if (
            type(job.started_at) is not int
            or job.started_at > now
        ):
            raise LeaseRejected("WORKER_CLOCK_INVALID")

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
                AssessmentJob.evidence_manifest_sha256.is_(None),
                AssessmentJob.finished_at.is_(None),
            )
            .values(
                status="completed",
                finished_at=now,
                failure_code=None,
                evidence_manifest_sha256=sealed.manifest_sha256,
                evidence_artifact_count=artifact_count,
                coverage_status=coverage_status,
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
                event_type="assessment_job.completed",
                actor_id=claim.worker_id,
                actor_role="worker",
                engagement_id=claim.engagement_id,
                scope_digest=claim.scope_digest,
                created_at=now,
                details={
                    "jobId": claim.job_id,
                    "workerId": claim.worker_id,
                    "snapshotId": claim.snapshot_id,
                    "approvalId": claim.approval_id,
                    "previousStatus": "running",
                    "status": "completed",
                    "manifestSha256": sealed.manifest_sha256,
                    "artifactCount": artifact_count,
                    "coverageStatus": coverage_status,
                    "processStopConfirmed": True,
                },
            )
        )

        result = CompletedJob(
            job_id=claim.job_id,
            status="completed",
            evidence_manifest_sha256=sealed.manifest_sha256,
            evidence_artifact_count=artifact_count,
            coverage_status=coverage_status,
            finished_at=now,
        )

        db.commit()

        return result

    except OperationalError as error:
        db.rollback()

        code = getattr(
            error.orig, "sqlite_errorcode", None
        )

        if (
            isinstance(code, int)
            and (code & 0xFF) in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            )
        ):
            raise WorkerQueueBusy(
                "Assessment completion temporarily busy."
            ) from None

        raise

    except Exception:
        db.rollback()
        raise
