import time
import tarfile

from datetime import datetime, timezone
from types import SimpleNamespace

from sqlalchemy import select, update

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement
from app.models.finding_candidate import FindingImport
from app.models.finding_review import FindingReview
from app.models.finding_retest import FindingRetest
from app.models.source_snapshot import SourceSnapshot

from app.schemas.finding_retest import FindingRetestRequest

from app.services.finding_review import (
    ReviewRejected,
    load_review_context,
)

from app.services.finding_remediation import latest_remediation
from app.services.finding_ingestion import verify_existing_import
from app.services.finding_normalization import (
    normalize_completed_findings,
)

from app.services.dependency_retest import (
    DependencyRemovalRejected,
    verify_dependency_removal,
)

from app.services.snapshot_binding import SnapshotBindingError
from app.services.source_extraction import SourceExtractionError
from app.services.source_snapshot import SnapshotError


class RetestRejected(Exception):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def require(condition, reason):
    if not condition:
        raise RetestRejected(reason)


def latest_retest(db, remediation_id):
    return db.scalar(
        select(FindingRetest)
        .where(
            FindingRetest.remediation_id == remediation_id
        )
        .order_by(FindingRetest.revision.desc())
        .limit(1)
    )


def validate_relationship(
    original, retest, original_snapshot,
    retest_snapshot, remediation,
):
    require(
        original.id != retest.id
        and original.engagement_id == retest.engagement_id
        and original.mode == retest.mode == "web_source"
        and retest.status == "completed",
        "INVALID_RETEST_JOB",
    )

    require(
        original.snapshot_id == original_snapshot.id
        and retest.snapshot_id == retest_snapshot.id
        and original_snapshot.id != retest_snapshot.id
        and original_snapshot.engagement_id
        == retest_snapshot.engagement_id
        == original.engagement_id,
        "INVALID_RETEST_SNAPSHOT",
    )

    require(
        original.scope_digest != retest.scope_digest
        and original.approval_id != retest.approval_id,
        "INDEPENDENT_APPROVAL_REQUIRED",
    )

    require(
        retest_snapshot.git_commit
        == remediation.proposed_git_commit
        and retest_snapshot.git_commit
        != original_snapshot.git_commit,
        "REMEDIATION_COMMIT_MISMATCH",
    )

    require(
        retest.created_at >= remediation.created_at,
        "RETEST_PRECEDES_REMEDIATION",
    )


def matching_candidates(candidate, candidates):
    result = []

    for item in candidates:
        if (
            item.scanner != candidate.scanner
            or item.category != candidate.category
            or item.rule_id != candidate.rule_id
        ):
            continue

        if candidate.category == "dependency":
            matches = (
                item.package == candidate.package
                and item.ecosystem == candidate.ecosystem
            )
        else:
            matches = item.file == candidate.file

        if matches:
            result.append(item)

    return result


def load_context(
    db, engagement_id, candidate_id,
    reviewer_id, request,
):
    try:
        reviewer, engagement, candidate, original, receipt = (
            load_review_context(
                db,
                engagement_id,
                candidate_id,
                reviewer_id,
            )
        )

    except ReviewRejected as exc:
        raise RetestRejected(exc.reason) from None

    review = db.scalar(
        select(FindingReview)
        .where(
            FindingReview.candidate_id == candidate.id
        )
        .order_by(FindingReview.revision.desc())
        .limit(1)
    )

    require(
        review is not None
        and review.decision == "confirmed"
        and review.revision == request.expectedReviewRevision,
        "STALE_OR_UNCONFIRMED_REVIEW",
    )

    remediation = latest_remediation(db, review.id)

    require(
        remediation is not None
        and remediation.id == str(request.remediationId)
        and remediation.developer_id == review.assigned_developer_id,
        "STALE_REMEDIATION",
    )

    previous = latest_retest(db, remediation.id)

    revision = previous.revision if previous else 0

    require(
        revision == request.expectedRetestRevision,
        "STALE_RETEST_REVISION",
    )

    require(
        previous is None
        or previous.decision != "remediation_verified",
        "REMEDIATION_ALREADY_VERIFIED",
    )

    retest = db.get(
        AssessmentJob, str(request.retestJobId)
    )

    require(
        retest is not None
        and retest.engagement_id == engagement.id,
        "INVALID_RETEST_JOB",
    )

    retest_receipt = db.get(FindingImport, retest.id)

    require(
        retest_receipt is not None
        and bool(retest.evidence_manifest_sha256)
        and retest_receipt.manifest_sha256
        == retest.evidence_manifest_sha256,
        "RETEST_EVIDENCE_UNAVAILABLE",
    )

    original_snapshot = db.get(
        SourceSnapshot, original.snapshot_id
    )

    retest_snapshot = db.get(
        SourceSnapshot, retest.snapshot_id
    )

    require(
        original_snapshot is not None
        and retest_snapshot is not None,
        "SNAPSHOT_UNAVAILABLE",
    )

    validate_relationship(
        original,
        retest,
        original_snapshot,
        retest_snapshot,
        remediation,
    )

    return SimpleNamespace(
        reviewer=reviewer,
        engagement=engagement,
        candidate=candidate,
        original=original,
        original_receipt=receipt,
        original_snapshot=original_snapshot,
        retest=retest,
        retest_receipt=retest_receipt,
        retest_snapshot=retest_snapshot,
        remediation=remediation,
        revision=revision + 1,
    )


def verify_normalized(job, snapshot, normalized):
    require(
        job.id == normalized.job_id
        and job.snapshot_id == normalized.snapshot_id
        and snapshot.git_commit == normalized.git_commit
        and job.evidence_manifest_sha256
        == normalized.manifest_sha256
        and job.coverage_status
        == normalized.coverage_status,
        "EVIDENCE_CHANGED",
    )


def candidate_identity(candidate):
    return (
        candidate.id,
        candidate.fingerprint,
        candidate.scanner,
        candidate.category,
        candidate.rule_id,
        candidate.file,
        candidate.package,
        candidate.ecosystem,
        candidate.installed_version,
    )


def build_proof(context, normalized, decision):
    matches = matching_candidates(
        context.candidate,
        normalized.candidates,
    )

    if decision == "remediation_verified":
        require(
            not matches,
            "MATCHING_FINDING_STILL_PRESENT",
        )

        try:
            proof = verify_dependency_removal(
                context.original_snapshot,
                context.retest_snapshot,
                context.candidate,
            )

        except (
            DependencyRemovalRejected,
            SnapshotBindingError,
            SourceExtractionError,
            SnapshotError,
            OSError,
            ValueError,
            TypeError,
            tarfile.TarError,
        ):
            raise RetestRejected(
                "DEPENDENCY_REMOVAL_NOT_VERIFIED"
            ) from None

    elif decision == "still_present":
        require(
            bool(matches),
            "MATCHING_CANDIDATE_REQUIRED",
        )

        proof = {
            "method": "matching_candidate_present",
            "rule_id": context.candidate.rule_id,
        }

    else:
        proof = {
            "method": "coverage_inconclusive",
        }

    proof.update({
        "matching_candidate_count": len(matches),
        "original_coverage": context.original.coverage_status,
        "retest_coverage": context.retest.coverage_status,
    })

    return proof


def serialize_retest(record):
    return {
        "id": record.id,
        "remediationId": record.remediation_id,
        "retestJobId": record.retest_job_id,
        "reviewerId": record.reviewer_id,
        "retestRevision": record.revision,
        "decision": record.decision,
        "verificationMethod": record.verification_method,
        "originalManifestSha256":
            record.original_manifest_sha256,
        "retestManifestSha256":
            record.retest_manifest_sha256,
        "proof": record.proof,
        "note": record.note,
        "createdAt": datetime.fromtimestamp(
            record.created_at, timezone.utc
        ).isoformat(),
    }


def record_finding_retest(
    db, *, engagement_id, candidate_id,
    reviewer_id, request,
):
    require(
        not db.in_transaction(),
        "FRESH_SESSION_REQUIRED",
    )

    require(
        isinstance(request, FindingRetestRequest),
        "INVALID_REQUEST",
    )

    try:
        context = load_context(
            db, engagement_id, candidate_id,
            reviewer_id, request,
        )

        original = normalize_completed_findings(
            db, context.original.id
        )

        retest = normalize_completed_findings(
            db, context.retest.id
        )

        proof = build_proof(
            context, retest, request.decision
        )

        identity = candidate_identity(context.candidate)

        archive_hashes = (
            context.original_snapshot.archive_sha256,
            context.retest_snapshot.archive_sha256,
        )

        db.rollback()

        locked = db.execute(
            update(Engagement)
            .where(
                Engagement.id == str(engagement_id),
                Engagement.lead_pentester_id == str(reviewer_id),
            )
            .values(scope_digest=Engagement.scope_digest)
        )

        require(
            locked.rowcount == 1,
            "FINDING_NOT_ACCESSIBLE",
        )

        context = load_context(
            db, engagement_id, candidate_id,
            reviewer_id, request,
        )

        require(
            candidate_identity(context.candidate) == identity
            and archive_hashes == (
                context.original_snapshot.archive_sha256,
                context.retest_snapshot.archive_sha256,
            ),
            "EVIDENCE_CHANGED",
        )

        verify_normalized(
            context.original,
            context.original_snapshot,
            original,
        )

        verify_normalized(
            context.retest,
            context.retest_snapshot,
            retest,
        )

        verify_existing_import(
            db, context.original_receipt, original
        )

        verify_existing_import(
            db, context.retest_receipt, retest
        )

        now = int(time.time())

        record = FindingRetest(
            remediation_id=context.remediation.id,
            retest_job_id=context.retest.id,
            reviewer_id=context.reviewer.id,
            revision=context.revision,
            decision=request.decision,
            verification_method=proof["method"],
            original_manifest_sha256=original.manifest_sha256,
            retest_manifest_sha256=retest.manifest_sha256,
            proof=proof,
            note=request.note,
            created_at=now,
        )

        db.add(record)
        db.flush()

        db.add(AuditEvent(
            event_type="finding_retest.recorded",
            actor_id=context.reviewer.id,
            actor_role=context.reviewer.role,
            engagement_id=context.engagement.id,
            scope_digest=context.retest.scope_digest,
            created_at=now,
            details={
                "candidateId": context.candidate.id,
                "remediationId": context.remediation.id,
                "retestId": record.id,
                "retestRevision": record.revision,
                "originalJobId": context.original.id,
                "retestJobId": context.retest.id,
                "decision": record.decision,
                "verificationMethod": record.verification_method,
                "originalManifestSha256": original.manifest_sha256,
                "retestManifestSha256": retest.manifest_sha256,
            },
        ))

        result = serialize_retest(record)

        db.commit()

        return result

    except Exception:
        db.rollback()
        raise
