import hashlib
import json

from dataclasses import dataclass

from app.models.assessment_job import AssessmentJob
from app.models.source_snapshot import SourceSnapshot

from app.services import snapshot_storage as storage

from app.services.assessment_evidence import (
    verify_assessment_manifest,
)
from app.services.opengrep_adapter import (
    OpengrepExecutionError,
    normalize_source_file,
    read_checked_file,
)


REPORT_FILE = "results/noir/noir-results.json"

MAX_REPORT_BYTES = 16 * 1024 * 1024

HTTP_METHODS = {
    "GET", "POST", "PUT", "PATCH", "DELETE",
    "HEAD", "OPTIONS", "CONNECT", "TRACE",
    "ANY", "ALL", "*",
}


class EndpointInventoryRejected(Exception):
    pass


@dataclass(frozen=True, slots=True)
class DiscoveredEndpoint:
    fingerprint: str
    method: str
    route: str
    protocol: str
    source_files: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class NormalizedRoutes:
    reported_endpoint_count: int
    omitted_endpoint_count: int
    duplicate_endpoint_count: int
    unmapped_endpoint_count: int
    rejected_source_reference_count: int
    analysis_error_count: int
    endpoints: tuple[DiscoveredEndpoint, ...]


@dataclass(frozen=True, slots=True)
class EndpointInventory:
    job_id: str
    engagement_id: str
    snapshot_id: str
    git_commit: str
    manifest_sha256: str
    report_sha256: str
    coverage_status: str
    routes: NormalizedRoutes


@dataclass(frozen=True, slots=True)
class SourceEndpointAssociation:
    finding_fingerprint: str
    endpoint_fingerprint: str
    association_type: str = "same_source_file"


def route_identity(value):
    if not isinstance(value, dict):
        return None

    method = value.get("method")
    route = value.get("url")
    protocol = value.get("protocol")

    if not all(
        isinstance(item, str)
        for item in (method, route, protocol)
    ):
        return None

    method = method.upper()
    protocol = protocol.lower()

    if method not in HTTP_METHODS:
        return None

    if protocol not in {"http", "https"}:
        return None

    # Only relative static route paths are accepted.
    # No external destination or live URL is inferred.
    if (
        not route.startswith("/")
        or route.startswith("//")
        or len(route) > 4096
        or any(item in route for item in ("?", "#", "\\"))
        or any(
            char.isspace()
            or ord(char) < 32
            or ord(char) == 127
            for char in route
        )
    ):
        return None

    return protocol, method, route


def endpoint_fingerprint(
    engagement_id,
    protocol,
    method,
    route,
):
    encoded = json.dumps(
        [engagement_id, protocol, method, route],
        ensure_ascii=True,
        separators=(",", ":"),
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def normalize_noir_routes(
    engagement_id,
    report,
    source,
):
    if not isinstance(report, dict):
        raise EndpointInventoryRejected(
            "Invalid Noir report structure."
        )

    endpoints = report.get("endpoints")
    errors = report.get("errors")

    if not isinstance(endpoints, list):
        raise EndpointInventoryRejected(
            "Invalid Noir endpoint collection."
        )

    if not isinstance(errors, list):
        raise EndpointInventoryRejected(
            "Invalid Noir analysis error collection."
        )

    groups = {}
    omitted = 0
    rejected_references = 0

    for item in endpoints:
        identity = route_identity(item)

        if identity is None:
            omitted += 1
            continue

        files = groups.setdefault(identity, set())

        details = item.get("details")

        if not isinstance(details, dict):
            continue

        paths = details.get("code_paths", [])

        if not isinstance(paths, list):
            rejected_references += 1
            continue

        for reference in paths:
            if (
                not isinstance(reference, dict)
                or not isinstance(reference.get("path"), str)
            ):
                rejected_references += 1
                continue

            try:
                filename = normalize_source_file(
                    reference["path"],
                    source,
                )
            except (
                OpengrepExecutionError,
                OSError,
                ValueError,
                TypeError,
            ):
                rejected_references += 1
                continue

            files.add(str(filename))

    records = []

    for identity, files in sorted(groups.items()):
        protocol, method, route = identity

        records.append(DiscoveredEndpoint(
            fingerprint=endpoint_fingerprint(
                engagement_id,
                protocol,
                method,
                route,
            ),
            method=method,
            route=route,
            protocol=protocol,
            source_files=tuple(sorted(files)),
        ))

    return NormalizedRoutes(
        reported_endpoint_count=len(endpoints),
        omitted_endpoint_count=omitted,
        duplicate_endpoint_count=(
            len(endpoints) - omitted - len(records)
        ),
        unmapped_endpoint_count=sum(
            not record.source_files
            for record in records
        ),
        rejected_source_reference_count=rejected_references,
        analysis_error_count=len(errors),
        endpoints=tuple(records),
    )


def normalize_completed_endpoint_inventory(db, job_id):
    job = db.get(AssessmentJob, str(job_id))

    if (
        job is None
        or job.status != "completed"
        or job.mode != "web_source"
        or not job.evidence_manifest_sha256
    ):
        raise EndpointInventoryRejected(
            "Completed source assessment required."
        )

    workspace = (
        storage.DATA_ROOT
        / "assessment-workspaces"
        / job.id
    )

    manifest = verify_assessment_manifest(
        workspace,
        job.evidence_manifest_sha256,
    )

    expected = {
        "job_id": job.id,
        "engagement_id": job.engagement_id,
        "snapshot_id": job.snapshot_id,
        "approval_id": job.approval_id,
        "worker_id": job.worker_id,
        "scope_digest": job.scope_digest,
        "coverage_status": job.coverage_status,
    }

    if any(
        manifest.get(name) != value
        for name, value in expected.items()
    ):
        raise EndpointInventoryRejected(
            "Assessment evidence identity mismatch."
        )

    if len(manifest["artifacts"]) != job.evidence_artifact_count:
        raise EndpointInventoryRejected(
            "Assessment artifact count mismatch."
        )

    snapshot = db.get(SourceSnapshot, job.snapshot_id)

    if (
        snapshot is None
        or snapshot.engagement_id != job.engagement_id
        or snapshot.git_commit != manifest["git_commit"]
        or snapshot.archive_sha256 != manifest["archive_sha256"]
    ):
        raise EndpointInventoryRejected(
            "Source snapshot identity mismatch."
        )

    scanner = next(
        entry for entry in manifest["scanners"]
        if entry["scanner"] == "noir"
    )

    if scanner["report"]["file"] != REPORT_FILE:
        raise EndpointInventoryRejected(
            "Unexpected Noir evidence file."
        )

    raw = read_checked_file(
        workspace / REPORT_FILE,
        MAX_REPORT_BYTES,
        private=True,
    )

    digest = hashlib.sha256(raw).hexdigest()

    if digest != scanner["report"]["sha256"]:
        raise EndpointInventoryRejected(
            "Noir report checksum mismatch."
        )

    try:
        report = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError):
        raise EndpointInventoryRejected(
            "Invalid Noir JSON evidence."
        ) from None

    routes = normalize_noir_routes(
        job.engagement_id,
        report,
        workspace / "source",
    )

    if (
        routes.reported_endpoint_count
        != scanner["details"]["endpoint_count"]
        or routes.analysis_error_count
        != scanner["details"]["analysis_error_count"]
    ):
        raise EndpointInventoryRejected(
            "Noir evidence count mismatch."
        )

    partial = (
        scanner["status"] == "partial"
        or routes.omitted_endpoint_count > 0
        or routes.unmapped_endpoint_count > 0
        or routes.rejected_source_reference_count > 0
        or routes.analysis_error_count > 0
    )

    return EndpointInventory(
        job_id=job.id,
        engagement_id=job.engagement_id,
        snapshot_id=snapshot.id,
        git_commit=snapshot.git_commit,
        manifest_sha256=job.evidence_manifest_sha256,
        report_sha256=digest,
        coverage_status=(
            "partial" if partial else "review_required"
        ),
        routes=routes,
    )


def correlate_sast_candidates(routes, candidates):
    by_file = {}

    for endpoint in routes.endpoints:
        for filename in endpoint.source_files:
            by_file.setdefault(filename, []).append(
                endpoint.fingerprint
            )

    associations = set()

    for candidate in candidates:
        if (
            candidate.scanner != "opengrep"
            or candidate.category != "sast"
        ):
            continue

        for fingerprint in by_file.get(
            candidate.file, []
        ):
            associations.add(SourceEndpointAssociation(
                finding_fingerprint=candidate.fingerprint,
                endpoint_fingerprint=fingerprint,
            ))

    return tuple(sorted(
        associations,
        key=lambda item: (
            item.finding_fingerprint,
            item.endpoint_fingerprint,
        ),
    ))
