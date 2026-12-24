import time

from dataclasses import dataclass

from sqlalchemy import select, update

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement
from app.models.finding_candidate import (
    FindingImport,
    FindingCandidateRecord,
)
from app.models.finding_review import FindingReview
from app.models.user import User

from app.schemas.finding_review import FindingReviewRequest

from app.services.finding_ingestion import (
    verify_existing_import,
)
from app.services.finding_normalization import (
    normalize_completed_findings,
)


class ReviewRejected(Exception):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


@dataclass(frozen=True, slots=True)
class FindingReviewResult:
    review_id: str
    candidate_id: str
    revision: int
    status: str
    validated_severity: str | None
    assigned_developer_id: str | None
    reviewer_id: str
    created_at: int


def review_status(previous):
    if previous is None or previous.decision == "reopened":
        return "pending_review"

    return previous.decision


def validate_transition(previous, request):
    revision = previous.revision if previous else 0

    if request.expectedRevision != revision:
        raise ReviewRejected("STALE_REVIEW_REVISION")

    status = review_status(previous)

    if status == "pending_review":
        if request.decision not in {
            "confirmed", "false_positive"
        }:
            raise ReviewRejected("INVALID_REVIEW_TRANSITION")

    elif status in {"confirmed", "false_positive"}:
        if request.decision != "reopened":
            raise ReviewRejected("INVALID_REVIEW_TRANSITION")

    else:
        raise ReviewRejected("INVALID_REVIEW_STATE")

    return revision + 1


def load_review_context(
    db,
    engagement_id,
    candidate_id,
    reviewer_id,
):
    reviewer = db.get(User, str(reviewer_id))

    if (
        reviewer is None
        or reviewer.status != "active"
        or reviewer.role != "pentester"
    ):
        raise ReviewRejected("REVIEW_ROLE_DENIED")

    engagement = db.get(
        Engagement, str(engagement_id)
    )

    if (
        engagement is None
        or engagement.lead_pentester_id != reviewer.id
    ):
        raise ReviewRejected("FINDING_NOT_ACCESSIBLE")

    candidate = db.get(
        FindingCandidateRecord,
        str(candidate_id),
    )

    if candidate is None:
        raise ReviewRejected("FINDING_NOT_ACCESSIBLE")

    job = db.get(
        AssessmentJob,
        candidate.job_id,
    )

    if (
        job is None
        or job.engagement_id != engagement.id
    ):
        raise ReviewRejected("FINDING_NOT_ACCESSIBLE")

    receipt = db.get(FindingImport, job.id)

    if (
        receipt is None
        or job.status != "completed"
        or not job.evidence_manifest_sha256
        or receipt.manifest_sha256
        != job.evidence_manifest_sha256
    ):
        raise ReviewRejected("FINDING_EVIDENCE_UNAVAILABLE")

    return reviewer, engagement, candidate, job, receipt


def record_finding_review(
    db,
    *,
    engagement_id,
    candidate_id,
    reviewer_id,
    request,
):
    if db.in_transaction():
        raise ReviewRejected("FRESH_SESSION_REQUIRED")

    if not isinstance(request, FindingReviewRequest):
        raise ReviewRejected("INVALID_REVIEW_REQUEST")

    try:
        _, _, _, job, _ = load_review_context(
            db,
            engagement_id,
            candidate_id,
            reviewer_id,
        )

        # Reverify the original completed assessment.
        normalized = normalize_completed_findings(
            db,
            job.id,
        )

        db.rollback()

        # Serialize review changes within the engagement.
        locked = db.execute(
            update(Engagement)
            .where(
                Engagement.id == str(engagement_id),
                Engagement.lead_pentester_id
                == str(reviewer_id),
            )
            .values(scope_digest=Engagement.scope_digest)
        )

        if locked.rowcount != 1:
            raise ReviewRejected("FINDING_NOT_ACCESSIBLE")

        reviewer, engagement, candidate, job, receipt = (
            load_review_context(
                db,
                engagement_id,
                candidate_id,
                reviewer_id,
            )
        )

        if (
            job.id != normalized.job_id
            or job.snapshot_id != normalized.snapshot_id
            or job.evidence_manifest_sha256
            != normalized.manifest_sha256
            or job.coverage_status
            != normalized.coverage_status
        ):
            raise ReviewRejected("FINDING_EVIDENCE_CHANGED")

        verify_existing_import(
            db,
            receipt,
            normalized,
        )

        previous = db.scalar(
            select(FindingReview)
            .where(
                FindingReview.candidate_id == candidate.id
            )
            .order_by(FindingReview.revision.desc())
            .limit(1)
        )

        revision = validate_transition(
            previous,
            request,
        )

        developer_id = None

        if request.decision == "confirmed":
            developer = db.get(
                User,
                engagement.owner_developer_id,
            )

            if (
                developer is None
                or developer.status != "active"
                or developer.role != "developer"
                or developer.id == reviewer.id
            ):
                raise ReviewRejected(
                    "ACTIVE_ASSIGNED_DEVELOPER_REQUIRED"
                )

            developer_id = developer.id

        now = int(time.time())

        review = FindingReview(
            candidate_id=candidate.id,
            revision=revision,
            reviewer_id=reviewer.id,
            decision=request.decision,
            validated_severity=request.severity,
            assigned_developer_id=developer_id,
            note=request.note,
            created_at=now,
        )

        db.add(review)
        db.flush()

        status = review_status(review)

        db.add(AuditEvent(
            event_type="finding_review.recorded",
            actor_id=reviewer.id,
            actor_role=reviewer.role,
            engagement_id=engagement.id,
            scope_digest=job.scope_digest,
            created_at=now,
            details={
                "jobId": job.id,
                "candidateId": candidate.id,
                "reviewId": review.id,
                "revision": revision,
                "previousStatus": review_status(previous),
                "status": status,
                "decision": request.decision,
                "validatedSeverity": request.severity,
                "assignedDeveloperId": developer_id,
                "manifestSha256":
                    normalized.manifest_sha256,
            },
        ))

        result = FindingReviewResult(
            review_id=review.id,
            candidate_id=candidate.id,
            revision=revision,
            status=status,
            validated_severity=request.severity,
            assigned_developer_id=developer_id,
            reviewer_id=reviewer.id,
            created_at=now,
        )

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise
