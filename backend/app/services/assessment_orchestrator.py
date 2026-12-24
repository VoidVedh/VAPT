import hashlib

from dataclasses import dataclass
from pathlib import Path

from app.services.assessment_provenance import (
    capture_provenance,
    verify_provenance,
)

from app.services.noir_adapter import run_noir
from app.services.opengrep_adapter import run_opengrep
from app.services.trivy_adapter import run_trivy
from app.services.gitleaks_adapter import run_gitleaks

from app.services.opengrep_adapter import (
    read_checked_file,
    private_directory,
)

from app.services.worker_preflight import prepare_claimed_source
from app.services.worker_lease import renew_worker_lease


MAX_ARTIFACT_BYTES = 16 * 1024 * 1024

SCANNER_ORDER = (
    "noir",
    "opengrep",
    "trivy",
    "gitleaks",
)

ALLOWED_EXIT_CODES = {
    "noir": {0, 2},
    "opengrep": {0},
    "trivy": {0},
    "gitleaks": {0, 10},
}


class AssessmentExecutionError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class ArtifactIdentity:
    file: str
    size_bytes: int
    sha256: str


@dataclass(frozen=True, slots=True)
class ScannerExecution:
    scanner: str
    status: str
    exit_code: int
    duration_ms: int
    report: ArtifactIdentity
    console: ArtifactIdentity
    details: dict


@dataclass(frozen=True, slots=True)
class SourceAssessmentExecution:
    job_id: str
    engagement_id: str
    snapshot_id: str
    git_commit: str
    archive_sha256: str
    scope_digest: str
    workspace: Path
    source_file_count: int
    coverage_status: str
    scans: tuple[ScannerExecution, ...]
    configuration: tuple[ArtifactIdentity, ...]


def verify_artifact(workspace, filename, expected_file):
    expected = workspace / expected_file

    if (
        filename != expected
        or filename.parent.resolve(strict=True)
        != filename.parent
    ):
        raise AssessmentExecutionError(
            "Unexpected scanner artifact location."
        )

    private_directory(filename.parent)

    raw = read_checked_file(
        filename,
        MAX_ARTIFACT_BYTES,
        private=True,
    )

    return ArtifactIdentity(
        file=expected_file,
        size_bytes=len(raw),
        sha256=hashlib.sha256(raw).hexdigest(),
    )


def result_details(scanner, result):
    if scanner == "noir":
        return {
            "endpoint_count": result.endpoint_count,
            "analysis_error_count": result.analysis_error_count,
        }

    if scanner == "opengrep":
        return {
            "finding_count": result.report.finding_count,
            "analysis_error_count": result.report.analysis_error_count,
            "scanned_file_count": result.report.scanned_file_count,
            "unreported_file_count": result.unreported_file_count,
            "skipped_rule_count": result.report.skipped_rule_count,
            "skipped_path_count": result.report.skipped_path_count,
            "ruleset_sha256": result.ruleset_sha256,
        }

    if scanner == "trivy":
        return {
            "target_count": result.report.target_count,
            "package_count": result.report.package_count,
            "vulnerability_count": result.report.vulnerability_count,
            "database_snapshot_id": result.database_snapshot_id,
            "database_sha256": result.database_sha256,
            "database_manifest_sha256": result.database_manifest_sha256,
            "database_refresh_due": result.database_refresh_due,
        }

    if scanner == "gitleaks":
        return {
            "finding_count": result.report.finding_count,
            "policy_sha256": result.policy_sha256,
        }

    raise AssessmentExecutionError("Unknown scanner.")


def normalize_scanner_execution(scanner, result, source):
    if (
        result.scanner != scanner
        or result.snapshot_id != source.snapshot_id
        or result.git_commit != source.git_commit
        or result.status not in ("completed", "partial")
        or result.exit_code not in ALLOWED_EXIT_CODES[scanner]
        or type(result.duration_ms) is not int
        or result.duration_ms < 0
    ):
        raise AssessmentExecutionError(
            "Unexpected scanner execution identity."
        )

    report = verify_artifact(
        source.workspace,
        result.report_file,
        f"results/{scanner}/{scanner}-results.json",
    )

    console = verify_artifact(
        source.workspace,
        result.console_file,
        f"{scanner}-console.log",
    )

    expected_hash = (
        result.report_sha256
        if scanner == "noir"
        else result.report.report_sha256
    )

    if report.sha256 != expected_hash:
        raise AssessmentExecutionError(
            "Scanner report changed after validation."
        )

    return ScannerExecution(
        scanner=scanner,
        status=result.status,
        exit_code=result.exit_code,
        duration_ms=result.duration_ms,
        report=report,
        console=console,
        details=result_details(scanner, result),
    )


def execute_source_assessment(
    session_factory,
    claim,
    *,
    database_snapshot_id,
):
    # A single approved source extraction per job.
    prepared = prepare_claimed_source(
        session_factory,
        claim,
    )

    source = prepared.source

    def heartbeat():
        with session_factory() as db:
            renew_worker_lease(db, claim)

    heartbeat()

    captured = capture_provenance(
        source.workspace,
        database_snapshot_id,
    )

    runners = (
        ("noir", run_noir),
        ("opengrep", run_opengrep),
        ("trivy", run_trivy),
        ("gitleaks", run_gitleaks),
    )

    executions = []

    for scanner, runner in runners:
        heartbeat()

        if scanner == "trivy":
            result = runner(
                session_factory,
                claim,
                prepared,
                database_snapshot_id=database_snapshot_id,
            )
        else:
            result = runner(
                session_factory,
                claim,
                prepared,
            )

        execution = normalize_scanner_execution(
            scanner,
            result,
            source,
        )

        executions.append(execution)

        heartbeat()

    if tuple(
        item.scanner for item in executions
    ) != SCANNER_ORDER:
        raise AssessmentExecutionError(
            "Required scanner execution is incomplete."
        )

    verify_provenance(
        source.workspace,
        database_snapshot_id,
        captured,
    )

    configuration = tuple(
        verify_artifact(
            source.workspace,
            source.workspace / "provenance" / name,
            "provenance/" + name,
        )
        for name in sorted(captured)
    )

    heartbeat()

    coverage_status = (
        "partial"
        if any(
            item.status == "partial"
            for item in executions
        )
        else "review_required"
    )

    return SourceAssessmentExecution(
        job_id=claim.job_id,
        engagement_id=claim.engagement_id,
        snapshot_id=source.snapshot_id,
        git_commit=source.git_commit,
        archive_sha256=source.archive_sha256,
        scope_digest=claim.scope_digest,
        workspace=source.workspace,
        source_file_count=source.file_count,
        coverage_status=coverage_status,
        scans=tuple(executions),
        configuration=configuration,
    )
