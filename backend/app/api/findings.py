import sqlite3

from sqlalchemy.exc import OperationalError

from app.api.auth import require_roles
from app.schemas.finding_review import FindingReviewRequest

from app.models.finding_remediation import FindingRemediation

from app.models.finding_retest import FindingRetest
from app.schemas.finding_retest import FindingRetestRequest
from app.services.finding_remediation import latest_remediation

from app.services.finding_retest import (
    RetestRejected,
    record_finding_retest,
    serialize_retest,
)


from app.schemas.finding_remediation import (
    RemediationSubmissionRequest,
)

from app.services.finding_remediation import (
    RemediationRejected,
    record_finding_remediation,
    serialize_remediation,
)


from app.services.finding_review import (
    ReviewRejected,
    record_finding_review,
)
from app.services.finding_ingestion import (
    FindingImportRejected,
)
from app.services.finding_normalization import (
    NormalizationRejected,
)
from app.services.assessment_evidence import EvidenceError
from app.services.assessment_orchestrator import (
    AssessmentExecutionError,
)
from app.services.opengrep_adapter import (
    OpengrepExecutionError,
)

from datetime import datetime, timezone
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy import func, select
from sqlalchemy.orm import Session, aliased

from app.api.auth import envelope, get_auth_context
from app.database.session import get_db

from app.models.assessment_job import AssessmentJob
from app.models.engagement import Engagement
from app.models.finding_candidate import (
    FindingImport,
    FindingCandidateRecord,
)
from app.models.finding_review import FindingReview

from app.services.finding_review import review_status


router = APIRouter(
    prefix="/api/v1",
    tags=["Findings"],
)


def accessible_engagement(db, engagement_id, user):
    engagement = db.get(Engagement, engagement_id)

    if engagement is None or user.status != "active":
        raise HTTPException(404, "Engagement not found.")

    permitted = (
        user.role == "administrator"
        or (
            user.role == "pentester"
            and engagement.lead_pentester_id == user.id
        )
        or (
            user.role == "developer"
            and engagement.owner_developer_id == user.id
        )
        or (
            user.role == "approver"
            and engagement.approver_id == user.id
        )
    )

    if not permitted:
        raise HTTPException(404, "Engagement not found.")

    return engagement


def finding_query(engagement_id, user):
    latest = aliased(FindingReview)

    latest_id = (
        select(FindingReview.id)
        .where(
            FindingReview.candidate_id
            == FindingCandidateRecord.id
        )
        .order_by(FindingReview.revision.desc())
        .limit(1)
        .correlate(FindingCandidateRecord)
        .scalar_subquery()
    )

    query = (
        select(
            FindingCandidateRecord,
            AssessmentJob,
            FindingImport,
            latest,
        )
        .select_from(FindingCandidateRecord)
        .join(
            FindingImport,
            FindingImport.job_id
            == FindingCandidateRecord.job_id,
        )
        .join(
            AssessmentJob,
            AssessmentJob.id == FindingImport.job_id,
        )
        .outerjoin(latest, latest.id == latest_id)
        .where(
            AssessmentJob.engagement_id == engagement_id,
            AssessmentJob.status == "completed",
            AssessmentJob.evidence_manifest_sha256
            == FindingImport.manifest_sha256,
        )
    )

    if user.role == "developer":
        query = query.where(
            latest.decision == "confirmed",
            latest.assigned_developer_id == user.id,
        )

    return query


def serialize_finding(
    candidate,
    job,
    receipt,
    review,
    *,
    detail=False,
):
    data = {
        "id": candidate.id,
        "engagementId": job.engagement_id,
        "jobId": job.id,
        "snapshotId": job.snapshot_id,
        "fingerprint": candidate.fingerprint,
        "scanner": candidate.scanner,
        "category": candidate.category,
        "ruleId": candidate.rule_id,
        "file": candidate.file,
        "startLine": candidate.start_line,
        "endLine": candidate.end_line,
        "candidateSeverity": candidate.severity,
        "scannerSeverity": candidate.scanner_severity,
        "validatedSeverity": (
            review.validated_severity if review else None
        ),
        "reviewStatus": review_status(review),
        "reviewRevision": (
            review.revision if review else 0
        ),
        "reviewerId": (
            review.reviewer_id if review else None
        ),
        "assignedDeveloperId": (
            review.assigned_developer_id if review else None
        ),
        "reviewedAt": (
            datetime.fromtimestamp(
                review.created_at,
                timezone.utc,
            ).isoformat()
            if review else None
        ),
        "ecosystem": candidate.ecosystem,
        "package": candidate.package,
        "installedVersion": candidate.installed_version,
        "fixedVersion": candidate.fixed_version,
        "remediation": candidate.remediation,
        "coverageStatus": job.coverage_status,
        "evidence": {
            "file": candidate.evidence_file,
            "sha256": candidate.evidence_sha256,
            "manifestSha256": receipt.manifest_sha256,
        },
    }

    if detail:
        data["reviewNote"] = review.note if review else None

    return data


@router.get("/engagements/{engagement_id}/findings")
def list_findings(
    engagement_id: str,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    job_id: UUID | None = Query(None, alias="jobId"),
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    user = auth[1]

    engagement = accessible_engagement(
        db, engagement_id, user
    )

    query = finding_query(engagement.id, user)

    if job_id is not None:
        query = query.where(
            AssessmentJob.id == str(job_id)
        )

    total = db.scalar(
        select(func.count()).select_from(
            query.subquery()
        )
    )

    rows = db.execute(
        query.order_by(
            AssessmentJob.finished_at.desc(),
            FindingCandidateRecord.id,
        )
        .offset(offset)
        .limit(limit)
    ).all()

    return envelope({
        "items": [
            serialize_finding(*row)
            for row in rows
        ],
        "total": total,
        "limit": limit,
        "offset": offset,
    })


@router.get(
    "/engagements/{engagement_id}/findings/{candidate_id}"
)
def get_finding(
    engagement_id: str,
    candidate_id: UUID,
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    user = auth[1]

    engagement = accessible_engagement(
        db, engagement_id, user
    )

    row = db.execute(
        finding_query(
            engagement.id, user
        ).where(
            FindingCandidateRecord.id
            == str(candidate_id)
        )
    ).one_or_none()

    if row is None:
        raise HTTPException(404, "Finding not found.")

    return envelope(
        serialize_finding(*row, detail=True)
    )


@router.post(
    "/engagements/{engagement_id}/findings/{candidate_id}/reviews",
    status_code=201,
)
def create_finding_review(
    engagement_id: str,
    candidate_id: UUID,
    payload: FindingReviewRequest,
    db: Session = Depends(get_db),
    user=Depends(require_roles("pentester")),
):
    # The reviewer identity comes exclusively from
    # the authenticated session.
    reviewer_id = user.id
    bind = db.get_bind()

    # Authentication is read-only. Release its transaction
    # before opening the independent review transaction.
    db.rollback()

    try:
        with Session(bind=bind) as review_db:
            result = record_finding_review(
                review_db,
                engagement_id=engagement_id,
                candidate_id=str(candidate_id),
                reviewer_id=reviewer_id,
                request=payload,
            )

    except ReviewRejected as exc:
        if exc.reason == "REVIEW_ROLE_DENIED":
            raise HTTPException(
                403, "Insufficient review permissions."
            ) from None

        if exc.reason == "FINDING_NOT_ACCESSIBLE":
            raise HTTPException(
                404, "Finding not found."
            ) from None

        if exc.reason == "STALE_REVIEW_REVISION":
            raise HTTPException(
                409, "Finding review has changed. Refresh and retry."
            ) from None

        if exc.reason == "FRESH_SESSION_REQUIRED":
            raise HTTPException(
                500, "Review transaction unavailable."
            ) from None

        raise HTTPException(
            409,
            "Review cannot be applied in the current state.",
        ) from None

    except (
        FindingImportRejected,
        NormalizationRejected,
        EvidenceError,
        AssessmentExecutionError,
        OpengrepExecutionError,
    ):
        raise HTTPException(
            409,
            "Finding evidence failed verification.",
        ) from None

    except OperationalError as exc:
        code = getattr(
            exc.orig,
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
            raise HTTPException(
                503,
                "Review database temporarily busy.",
            ) from None

        raise

    return envelope({
        "id": result.review_id,
        "candidateId": result.candidate_id,
        "reviewRevision": result.revision,
        "reviewStatus": result.status,
        "validatedSeverity": result.validated_severity,
        "assignedDeveloperId": result.assigned_developer_id,
        "reviewerId": result.reviewer_id,
        "reviewedAt": datetime.fromtimestamp(
            result.created_at,
            timezone.utc,
        ).isoformat(),
    })


@router.get(
    "/engagements/{engagement_id}/findings/{candidate_id}/remediations"
)
def list_remediation_submissions(
    engagement_id: str,
    candidate_id: UUID,
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    user = auth[1]

    engagement = accessible_engagement(
        db, engagement_id, user
    )

    row = db.execute(
        finding_query(engagement.id, user)
        .where(
            FindingCandidateRecord.id == str(candidate_id)
        )
    ).one_or_none()

    if row is None:
        raise HTTPException(404, "Finding not found.")

    _, _, _, review = row

    records = []

    if review is not None and review.decision == "confirmed":
        query = select(FindingRemediation).where(
            FindingRemediation.finding_review_id == review.id
        )

        if user.role == "developer":
            query = query.where(
                FindingRemediation.developer_id == user.id
            )

        records = db.scalars(
            query.order_by(
                FindingRemediation.revision.desc()
            ).limit(50)
        ).all()

    return envelope({
        "currentReviewRevision": review.revision if review else 0,
        "currentRemediationRevision": (
            records[0].revision if records else 0
        ),
        "items": [
            serialize_remediation(record, review)
            for record in records
        ],
    })


@router.post(
    "/engagements/{engagement_id}/findings/{candidate_id}/remediations",
    status_code=201,
)
def create_remediation_submission(
    engagement_id: str,
    candidate_id: UUID,
    payload: RemediationSubmissionRequest,
    db: Session = Depends(get_db),
    user=Depends(require_roles("developer")),
):
    developer_id = user.id
    bind = db.get_bind()

    db.rollback()

    try:
        with Session(bind=bind) as remediation_db:
            result = record_finding_remediation(
                remediation_db,
                engagement_id=engagement_id,
                candidate_id=str(candidate_id),
                developer_id=developer_id,
                request=payload,
            )

    except RemediationRejected as exc:
        if exc.reason == "DEVELOPER_ROLE_REQUIRED":
            raise HTTPException(
                403, "Insufficient remediation permissions."
            ) from None

        if exc.reason == "FINDING_NOT_ACCESSIBLE":
            raise HTTPException(
                404, "Finding not found."
            ) from None

        if exc.reason == "FRESH_SESSION_REQUIRED":
            raise HTTPException(
                500, "Remediation transaction unavailable."
            ) from None

        if exc.reason == "ORIGINAL_COMMIT_UNCHANGED":
            raise HTTPException(
                409, "Proposed commit must differ from the assessed commit."
            ) from None

        if exc.reason in {
            "STALE_REVIEW_REVISION",
            "STALE_REMEDIATION_REVISION",
        }:
            raise HTTPException(
                409, "Finding or remediation revision changed. Refresh."
            ) from None

        raise HTTPException(
            409, "Remediation cannot be submitted."
        ) from None

    except (
        FindingImportRejected,
        NormalizationRejected,
        EvidenceError,
        AssessmentExecutionError,
        OpengrepExecutionError,
    ):
        raise HTTPException(
            409, "Finding evidence failed verification."
        ) from None

    except OperationalError as exc:
        code = getattr(exc.orig, "sqlite_errorcode", None)

        if (
            isinstance(code, int)
            and (code & 0xFF) in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            )
        ):
            raise HTTPException(
                503, "Remediation database temporarily busy."
            ) from None

        raise

    return envelope(result)


@router.get(
    "/engagements/{engagement_id}/findings/{candidate_id}/retests"
)
def list_finding_retests(
    engagement_id: str,
    candidate_id: UUID,
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    user = auth[1]

    engagement = accessible_engagement(
        db, engagement_id, user
    )

    row = db.execute(
        finding_query(engagement.id, user).where(
            FindingCandidateRecord.id == str(candidate_id)
        )
    ).one_or_none()

    if row is None:
        raise HTTPException(404, "Finding not found.")

    _, _, _, review = row

    remediation = None
    records = []

    if review and review.decision == "confirmed":
        remediation = latest_remediation(db, review.id)

    if remediation:
        records = db.scalars(
            select(FindingRetest)
            .where(
                FindingRetest.remediation_id == remediation.id
            )
            .order_by(FindingRetest.revision.desc())
            .limit(50)
        ).all()

    return envelope({
        "currentReviewRevision": review.revision if review else 0,
        "currentRemediationId": remediation.id if remediation else None,
        "currentRetestRevision": (
            records[0].revision if records else 0
        ),
        "status": (
            records[0].decision if records
            else "awaiting_retest" if remediation
            else "not_submitted"
        ),
        "items": [
            serialize_retest(record) for record in records
        ],
    })


@router.post(
    "/engagements/{engagement_id}/findings/{candidate_id}/retests",
    status_code=201,
)
def create_retest_decision(
    engagement_id: str,
    candidate_id: UUID,
    payload: FindingRetestRequest,
    db: Session = Depends(get_db),
    user=Depends(require_roles("pentester")),
):
    reviewer_id = user.id
    bind = db.get_bind()

    db.rollback()

    try:
        with Session(bind=bind) as retest_db:
            result = record_finding_retest(
                retest_db,
                engagement_id=engagement_id,
                candidate_id=str(candidate_id),
                reviewer_id=reviewer_id,
                request=payload,
            )

    except RetestRejected as exc:
        if exc.reason == "REVIEW_ROLE_DENIED":
            raise HTTPException(
                403, "Insufficient retest permissions."
            ) from None

        if exc.reason == "FINDING_NOT_ACCESSIBLE":
            raise HTTPException(
                404, "Finding not found."
            ) from None

        if exc.reason == "FRESH_SESSION_REQUIRED":
            raise HTTPException(
                500, "Retest transaction unavailable."
            ) from None

        raise HTTPException(
            409, exc.reason
        ) from None

    except (
        FindingImportRejected,
        NormalizationRejected,
        EvidenceError,
        AssessmentExecutionError,
        OpengrepExecutionError,
    ):
        raise HTTPException(
            409, "Retest evidence verification failed."
        ) from None

    except OperationalError as exc:
        code = getattr(exc.orig, "sqlite_errorcode", None)

        if (
            isinstance(code, int)
            and (code & 0xFF) in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            )
        ):
            raise HTTPException(
                503, "Retest database temporarily busy."
            ) from None

        raise

    return envelope(result)
