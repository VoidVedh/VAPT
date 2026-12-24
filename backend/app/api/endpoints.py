from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from sqlalchemy.orm import Session

from app.api.auth import envelope, get_auth_context
from app.api.findings import (
    accessible_engagement,
    finding_query,
)

from app.database.session import get_db
from app.models.assessment_job import AssessmentJob
from app.services.assessment_evidence import EvidenceError
from app.services.assessment_orchestrator import (
    AssessmentExecutionError,
)
from app.services.opengrep_adapter import (
    OpengrepExecutionError,
)
from app.services.endpoint_inventory import (
    EndpointInventoryRejected,
    normalize_completed_endpoint_inventory,
    correlate_sast_candidates,
)
from app.services.finding_normalization import (
    NormalizationRejected,
    normalize_completed_findings,
)
from app.services.finding_ingestion import (
    FindingImportRejected,
    verify_existing_import,
)


router = APIRouter(
    prefix="/api/v1",
    tags=["Endpoint Inventory"],
)


EVIDENCE_ERRORS = (
    EvidenceError,
    AssessmentExecutionError,
    OpengrepExecutionError,
    EndpointInventoryRejected,
    NormalizationRejected,
    FindingImportRejected,
)


def serialize_endpoint(endpoint):
    return {
        "fingerprint": endpoint.fingerprint,
        "method": endpoint.method,
        "route": endpoint.route,
        "protocol": endpoint.protocol,
        "sourceFiles": list(endpoint.source_files),
        "discoveryType": "static",
    }


@router.get(
    "/engagements/{engagement_id}"
    "/assessment-jobs/{job_id}/endpoints"
)
def list_discovered_endpoints(
    engagement_id: str,
    job_id: UUID,
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    user = auth[1]

    engagement = accessible_engagement(
        db, engagement_id, user
    )

    if user.role not in {
        "administrator",
        "pentester",
        "approver",
    }:
        raise HTTPException(
            403,
            "Endpoint inventory permission required.",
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
        inventory = normalize_completed_endpoint_inventory(
            db, job.id
        )
    except EVIDENCE_ERRORS:
        raise HTTPException(
            409, "Endpoint evidence failed verification."
        ) from None

    routes = inventory.routes

    return envelope({
        "jobId": inventory.job_id,
        "snapshotId": inventory.snapshot_id,
        "gitCommit": inventory.git_commit,
        "manifestSha256": inventory.manifest_sha256,
        "reportSha256": inventory.report_sha256,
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
        "limit": limit,
        "offset": offset,
        "items": [
            serialize_endpoint(endpoint)
            for endpoint in routes.endpoints[
                offset:offset + limit
            ]
        ],
    })


@router.get(
    "/engagements/{engagement_id}"
    "/findings/{candidate_id}/endpoints"
)
def get_finding_endpoints(
    engagement_id: str,
    candidate_id: UUID,
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    user = auth[1]

    engagement = accessible_engagement(
        db, engagement_id, user
    )

    from app.models.finding_candidate import (
        FindingCandidateRecord,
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

    candidate, job, receipt, _ = row

    if (
        candidate.scanner != "opengrep"
        or candidate.category != "sast"
    ):
        return envelope({
            "candidateId": candidate.id,
            "associationType": "not_applicable",
            "items": [],
        })

    try:
        inventory = normalize_completed_endpoint_inventory(
            db, job.id
        )

        normalized = normalize_completed_findings(
            db, job.id
        )

        verify_existing_import(
            db, receipt, normalized
        )

        if (
            inventory.manifest_sha256
            != normalized.manifest_sha256
        ):
            raise EndpointInventoryRejected(
                "Assessment evidence mismatch."
            )

        associations = correlate_sast_candidates(
            inventory.routes,
            (candidate,),
        )

    except EVIDENCE_ERRORS:
        raise HTTPException(
            409, "Finding association evidence failed verification."
        ) from None

    matched = {
        item.endpoint_fingerprint
        for item in associations
    }

    return envelope({
        "candidateId": candidate.id,
        "associationType": "same_source_file",
        "reachabilityVerified": False,
        "manifestSha256": inventory.manifest_sha256,
        "items": [
            {
                "fingerprint": endpoint.fingerprint,
                "method": endpoint.method,
                "route": endpoint.route,
                "protocol": endpoint.protocol,
                "matchedSourceFile": candidate.file,
            }
            for endpoint in inventory.routes.endpoints
            if endpoint.fingerprint in matched
        ],
    })
