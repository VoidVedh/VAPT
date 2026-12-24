from app.models.finding_retest import FindingRetest
import time

from datetime import datetime, timezone

from sqlalchemy import select, update

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement
from app.models.finding_candidate import (
    FindingImport,
    FindingCandidateRecord,
)
from app.models.finding_review import FindingReview
from app.models.finding_remediation import FindingRemediation
from app.models.source_snapshot import SourceSnapshot
from app.models.user import User

from app.schemas.finding_remediation import (
    RemediationSubmissionRequest,
)

from app.services.finding_ingestion import verify_existing_import
from app.services.finding_normalization import (
    normalize_completed_findings,
)


class RemediationRejected(Exception):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def latest_remediation(db, review_id):
    return db.scalar(
        select(FindingRemediation)
        .where(
            FindingRemediation.finding_review_id == review_id
        )
        .order_by(FindingRemediation.revision.desc())
        .limit(1)
    )


def require_remediation_open(db, previous):
    if previous is None:
        return

    verified = db.scalar(
        select(FindingRetest.id)
        .where(
            FindingRetest.remediation_id == previous.id,
            FindingRetest.decision == "remediation_verified",
        )
        .limit(1)
    )

    if verified is not None:
        raise RemediationRejected(
            "REMEDIATION_ALREADY_VERIFIED"
        )


def validate_submission(review, previous, snapshot, request):
    if review is None or review.decision != "confirmed":
        raise RemediationRejected("CONFIRMED_FINDING_REQUIRED")

    if request.expectedReviewRevision != review.revision:
        raise RemediationRejected("STALE_REVIEW_REVISION")

    revision = previous.revision if previous else 0

    if request.expectedRemediationRevision != revision:
        raise RemediationRejected("STALE_REMEDIATION_REVISION")

    if request.proposedGitCommit == snapshot.git_commit:
        raise RemediationRejected("ORIGINAL_COMMIT_UNCHANGED")

    return revision + 1


def load_remediation_context(
    db, engagement_id, candidate_id, developer_id
):
    developer = db.get(User, str(developer_id))

    if (
        developer is None
        or developer.role != "developer"
        or developer.status != "active"
    ):
        raise RemediationRejected("DEVELOPER_ROLE_REQUIRED")

    engagement = db.get(Engagement, str(engagement_id))

    if (
        engagement is None
        or engagement.owner_developer_id != developer.id
    ):
        raise RemediationRejected("FINDING_NOT_ACCESSIBLE")

    candidate = db.get(
        FindingCandidateRecord, str(candidate_id)
    )

    if candidate is None:
        raise RemediationRejected("FINDING_NOT_ACCESSIBLE")

    job = db.get(AssessmentJob, candidate.job_id)

    if job is None or job.engagement_id != engagement.id:
        raise RemediationRejected("FINDING_NOT_ACCESSIBLE")

    receipt = db.get(FindingImport, job.id)

    if (
        receipt is None
        or job.status != "completed"
        or not job.evidence_manifest_sha256
        or receipt.manifest_sha256
        != job.evidence_manifest_sha256
    ):
        raise RemediationRejected("EVIDENCE_UNAVAILABLE")

    review = db.scalar(
        select(FindingReview)
        .where(FindingReview.candidate_id == candidate.id)
        .order_by(FindingReview.revision.desc())
        .limit(1)
    )

    if (
        review is None
        or review.decision != "confirmed"
        or review.assigned_developer_id != developer.id
    ):
        raise RemediationRejected("FINDING_NOT_ACCESSIBLE")

    snapshot = db.get(SourceSnapshot, job.snapshot_id)

    if (
        snapshot is None
        or snapshot.engagement_id != engagement.id
    ):
        raise RemediationRejected("SNAPSHOT_UNAVAILABLE")

    return (
        developer, engagement, candidate,
        job, receipt, review, snapshot,
    )


def serialize_remediation(record, review):
    return {
        "id": record.id,
        "candidateId": review.candidate_id,
        "reviewId": review.id,
        "reviewRevision": review.revision,
        "remediationRevision": record.revision,
        "developerId": record.developer_id,
        "proposedGitCommit": record.proposed_git_commit,
        "note": record.note,
        "status": "submitted",
        "createdAt": datetime.fromtimestamp(
            record.created_at, timezone.utc
        ).isoformat(),
    }


def record_finding_remediation(
    db, *, engagement_id, candidate_id,
    developer_id, request,
):
    if db.in_transaction():
        raise RemediationRejected("FRESH_SESSION_REQUIRED")

    if not isinstance(request, RemediationSubmissionRequest):
        raise RemediationRejected("INVALID_REQUEST")

    try:
        context = load_remediation_context(
            db, engagement_id, candidate_id, developer_id
        )

        _, _, _, job, _, review, snapshot = context

        previous = latest_remediation(db, review.id)

        require_remediation_open(db, previous)

        validate_submission(
            review,
            previous,
            snapshot,
            request,
        )

        normalized = normalize_completed_findings(db, job.id)

        db.rollback()

        # Serialize submissions and reviews using the same lock.
        locked = db.execute(
            update(Engagement)
            .where(
                Engagement.id == str(engagement_id),
                Engagement.owner_developer_id == str(developer_id),
            )
            .values(scope_digest=Engagement.scope_digest)
        )

        if locked.rowcount != 1:
            raise RemediationRejected("FINDING_NOT_ACCESSIBLE")

        (
            developer, engagement, candidate,
            job, receipt, review, snapshot,
        ) = load_remediation_context(
            db, engagement_id, candidate_id, developer_id
        )

        if (
            job.id != normalized.job_id
            or job.snapshot_id != normalized.snapshot_id
            or job.evidence_manifest_sha256
            != normalized.manifest_sha256
            or job.coverage_status != normalized.coverage_status
        ):
            raise RemediationRejected("EVIDENCE_CHANGED")

        verify_existing_import(db, receipt, normalized)

        previous = latest_remediation(db, review.id)

        require_remediation_open(db, previous)

        revision = validate_submission(
            review,
            previous,
            snapshot,
            request,
        )

        now = int(time.time())

        record = FindingRemediation(
            finding_review_id=review.id,
            developer_id=developer.id,
            revision=revision,
            proposed_git_commit=request.proposedGitCommit,
            note=request.note,
            created_at=now,
        )

        db.add(record)
        db.flush()

        db.add(AuditEvent(
            event_type="finding_remediation.submitted",
            actor_id=developer.id,
            actor_role=developer.role,
            engagement_id=engagement.id,
            scope_digest=job.scope_digest,
            created_at=now,
            details={
                "jobId": job.id,
                "candidateId": candidate.id,
                "reviewId": review.id,
                "reviewRevision": review.revision,
                "remediationId": record.id,
                "remediationRevision": revision,
                "proposedGitCommit": record.proposed_git_commit,
                "manifestSha256": normalized.manifest_sha256,
            },
        ))

        result = serialize_remediation(record, review)

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise
