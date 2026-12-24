from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
)

from sqlalchemy.orm import Session

from app.api.auth import envelope, get_auth_context

from app.api.assessments import serialize_job

from app.api.findings import (
    accessible_engagement,
    finding_query,
    serialize_finding,
)

from app.api.endpoints import (
    EVIDENCE_ERRORS,
    serialize_endpoint,
)

from app.database.session import get_db

from app.models.assessment_job import AssessmentJob
from app.models.finding_candidate import FindingImport
from app.models.source_snapshot import SourceSnapshot

from app.services import finding_normalization

from app.services.assessment_evidence import (
    verify_assessment_manifest,
)

from app.services.endpoint_inventory import (
    normalize_completed_endpoint_inventory,
)

from app.services.finding_ingestion import verify_existing_import

from app.services.finding_remediation import (
    latest_remediation,
    serialize_remediation,
)

from app.services.finding_retest import (
    RetestRejected,
    latest_retest,
    validate_relationship,
    build_proof,
    serialize_retest,
)


router = APIRouter(
    prefix="/api/v1",
    tags=["Assessment Reports"],
)

MAX_REPORT_ENTRIES = 2000

REPORT_ROLES = {
    "administrator",
    "pentester",
    "approver",
}

SCANNER_METRICS = {
    "noir": (
        "endpoint_count",
        "analysis_error_count",
    ),
    "opengrep": (
        "finding_count",
        "analysis_error_count",
        "scanned_file_count",
        "unreported_file_count",
        "skipped_rule_count",
        "skipped_path_count",
        "ruleset_sha256",
    ),
    "trivy": (
        "target_count",
        "package_count",
        "vulnerability_count",
        "database_snapshot_id",
        "database_sha256",
        "database_manifest_sha256",
        "database_refresh_due",
    ),
    "gitleaks": (
        "finding_count",
        "policy_sha256",
    ),
}


class ReportRejected(Exception):
    pass


class ReportTooLarge(Exception):
    pass


def require(condition, message):
    if not condition:
        raise ReportRejected(message)


def verified_assessment(db, job):
    receipt = db.get(FindingImport, job.id)

    require(
        job.status == "completed"
        and receipt is not None
        and receipt.manifest_sha256
        == job.evidence_manifest_sha256,
        "Completed assessment evidence required.",
    )

    normalized = (
        finding_normalization.normalize_completed_findings(
            db, job.id
        )
    )

    verify_existing_import(
        db, receipt, normalized
    )

    snapshot = db.get(
        SourceSnapshot, job.snapshot_id
    )

    require(
        snapshot is not None
        and snapshot.engagement_id == job.engagement_id,
        "Source snapshot unavailable.",
    )

    return normalized, snapshot


def scanner_summaries(manifest):
    results = []

    for entry in manifest["scanners"]:
        scanner = entry["scanner"]

        require(
            scanner in SCANNER_METRICS,
            "Unexpected scanner identity.",
        )

        details = entry["details"]

        results.append({
            "scanner": scanner,
            "status": entry["status"],
            "exitCode": entry["exit_code"],
            "durationMs": entry["duration_ms"],
            "reportSha256": entry["report"]["sha256"],
            "reportSizeBytes": entry["report"]["size_bytes"],
            "metrics": {
                key: details[key]
                for key in SCANNER_METRICS[scanner]
                if key in details
            },
        })

    return results


def summarize_findings(findings):
    reviews = {
        "pending_review": 0,
        "confirmed": 0,
        "false_positive": 0,
    }

    remediation = {
        "not_submitted": 0,
        "awaiting_retest": 0,
        "remediation_verified": 0,
        "still_present": 0,
        "inconclusive": 0,
    }

    for item in findings:
        status = item["reviewStatus"]

        require(
            status in reviews,
            "Unexpected finding review status.",
        )

        reviews[status] += 1

        if status == "confirmed":
            outcome = item["remediationStatus"]

            require(
                outcome in remediation,
                "Unexpected remediation status.",
            )

            remediation[outcome] += 1

    return {
        "totalCandidates": len(findings),
        "pendingReview": reviews["pending_review"],
        "confirmedHistorically": reviews["confirmed"],
        "falsePositive": reviews["false_positive"],
        "verifiedRemediations":
            remediation["remediation_verified"],
        "confirmedOpen": (
            reviews["confirmed"]
            - remediation["remediation_verified"]
        ),
        "remediationCounts": remediation,
    }


def attach_remediation(
    db,
    candidate,
    job,
    snapshot,
    review,
    item,
    verified_cache,
):
    item.update({
        "remediationStatus": "not_submitted",
        "remediationSubmission": None,
        "retest": None,
    })

    if review is None or review.decision != "confirmed":
        return item

    remediation = latest_remediation(
        db, review.id
    )

    if remediation is None:
        return item

    require(
        remediation.developer_id
        == review.assigned_developer_id,
        "Remediation assignment mismatch.",
    )

    item["remediationSubmission"] = serialize_remediation(
        remediation, review
    )

    item["remediationStatus"] = "awaiting_retest"

    record = latest_retest(
        db, remediation.id
    )

    if record is None:
        return item

    retest_job = db.get(
        AssessmentJob, record.retest_job_id
    )

    require(
        retest_job is not None
        and retest_job.engagement_id == job.engagement_id,
        "Retest assessment unavailable.",
    )

    if retest_job.id not in verified_cache:
        verified_cache[retest_job.id] = verified_assessment(
            db, retest_job
        )

    normalized, retest_snapshot = (
        verified_cache[retest_job.id]
    )

    validate_relationship(
        job,
        retest_job,
        snapshot,
        retest_snapshot,
        remediation,
    )

    require(
        record.original_manifest_sha256
        == job.evidence_manifest_sha256
        and record.retest_manifest_sha256
        == normalized.manifest_sha256,
        "Retest evidence identity mismatch.",
    )

    context = SimpleNamespace(
        candidate=candidate,
        original=job,
        original_snapshot=snapshot,
        retest=retest_job,
        retest_snapshot=retest_snapshot,
    )

    proof = build_proof(
        context,
        normalized,
        record.decision,
    )

    require(
        proof == record.proof
        and proof["method"] == record.verification_method,
        "Retest proof no longer matches.",
    )

    item["retest"] = serialize_retest(record)
    item["remediationStatus"] = record.decision

    return item


def build_assessment_report(
    db, engagement, job, user
):
    require(
        user.status == "active"
        and user.role in REPORT_ROLES
        and job.engagement_id == engagement.id,
        "Report access denied.",
    )

    normalized, snapshot = verified_assessment(
        db, job
    )

    inventory = (
        normalize_completed_endpoint_inventory(
            db, job.id
        )
    )

    require(
        inventory.manifest_sha256
        == normalized.manifest_sha256
        and inventory.snapshot_id
        == normalized.snapshot_id,
        "Endpoint evidence identity mismatch.",
    )

    routes = inventory.routes

    if (
        len(normalized.candidates) > MAX_REPORT_ENTRIES
        or len(routes.endpoints) > MAX_REPORT_ENTRIES
    ):
        raise ReportTooLarge()

    workspace = (
        finding_normalization.storage.DATA_ROOT
        / "assessment-workspaces"
        / job.id
    )

    manifest = verify_assessment_manifest(
        workspace,
        job.evidence_manifest_sha256,
    )

    from app.models.finding_candidate import (
        FindingCandidateRecord,
    )

    rows = db.execute(
        finding_query(engagement.id, user)
        .where(AssessmentJob.id == job.id)
        .order_by(FindingCandidateRecord.id)
    ).all()

    require(
        len(rows) == len(normalized.candidates),
        "Finding inventory count mismatch.",
    )

    findings = []
    verified_cache = {}

    for candidate, finding_job, receipt, review in rows:
        item = serialize_finding(
            candidate,
            finding_job,
            receipt,
            review,
            detail=True,
        )

        findings.append(
            attach_remediation(
                db,
                candidate,
                job,
                snapshot,
                review,
                item,
                verified_cache,
            )
        )

    return {
        "schemaVersion": 1,
        "generatedAt": datetime.now(
            timezone.utc
        ).isoformat(),

        "engagement": {
            "id": engagement.id,
            "name": engagement.name,
            "environment": engagement.environment,
        },

        "assessment": {
            **serialize_job(job),
            "gitCommit": snapshot.git_commit,
            "archiveSha256": snapshot.archive_sha256,
            "archiveSizeBytes":
                snapshot.archive_size_bytes,
            "coverageStatus": job.coverage_status,
            "evidenceManifestSha256":
                job.evidence_manifest_sha256,
            "evidenceArtifactCount":
                job.evidence_artifact_count,
        },

        "summary": summarize_findings(findings),

        "scanners": scanner_summaries(manifest),

        "endpointInventory": {
            "coverageStatus": inventory.coverage_status,
            "reportedEndpointCount":
                routes.reported_endpoint_count,
            "omittedEndpointCount":
                routes.omitted_endpoint_count,
            "duplicateEndpointCount":
                routes.duplicate_endpoint_count,
            "unmappedEndpointCount":
                routes.unmapped_endpoint_count,
            "rejectedSourceReferenceCount":
                routes.rejected_source_reference_count,
            "analysisErrorCount":
                routes.analysis_error_count,
            "total": len(routes.endpoints),
            "items": [
                serialize_endpoint(endpoint)
                for endpoint in routes.endpoints
            ],
        },

        "findings": findings,

        "limitations": [
            "Source-only assessment; no runtime exploitation tested.",
            "Discovered endpoints are static source observations.",
            "Scanner candidates require independent review.",
            "Partial coverage is not equivalent to absence of vulnerabilities.",
            "Verified remediation is limited to the recorded verification method.",
            "Review and remediation status reflect records at report generation.",
        ],
    }


@router.get(
    "/engagements/{engagement_id}"
    "/assessment-jobs/{job_id}/report"
)
def get_assessment_report(
    engagement_id: str,
    job_id: UUID,
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    user = auth[1]

    engagement = accessible_engagement(
        db, engagement_id, user
    )

    if user.role not in REPORT_ROLES:
        raise HTTPException(
            403,
            "Assessment report permission required.",
        )

    job = db.get(AssessmentJob, str(job_id))

    if (
        job is None
        or job.engagement_id != engagement.id
    ):
        raise HTTPException(
            404, "Assessment not found."
        )

    if job.status != "completed":
        raise HTTPException(
            409, "Completed assessment required."
        )

    try:
        report = build_assessment_report(
            db, engagement, job, user
        )

    except ReportTooLarge:
        raise HTTPException(
            413, "Report exceeds supported export limits."
        ) from None

    except (
        *EVIDENCE_ERRORS,
        ReportRejected,
        RetestRejected,
    ):
        raise HTTPException(
            409, "Report evidence failed verification."
        ) from None

    return envelope(report)
