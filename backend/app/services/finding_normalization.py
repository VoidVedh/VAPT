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
    validate_opengrep_report,
)
from app.services.trivy_adapter import (
    validate_trivy_report,
)
from app.services.gitleaks_adapter import (
    validate_gitleaks_report,
)


class NormalizationRejected(Exception):
    pass


@dataclass(frozen=True, slots=True)
class FindingCandidate:
    fingerprint: str
    scanner: str
    category: str
    rule_id: str
    file: str
    start_line: int | None
    end_line: int | None
    severity: str
    scanner_severity: str | None
    ecosystem: str | None
    package: str | None
    installed_version: str | None
    fixed_version: str | None
    evidence_file: str
    evidence_sha256: str
    remediation: str
    review_status: str = "pending_review"


@dataclass(frozen=True, slots=True)
class NormalizedFindings:
    job_id: str
    engagement_id: str
    snapshot_id: str
    git_commit: str
    manifest_sha256: str
    coverage_status: str
    raw_candidate_count: int
    candidates: tuple[FindingCandidate, ...]


def report_name(scanner):
    return f"results/{scanner}/{scanner}-results.json"


def candidate_fingerprint(
    engagement_id,
    scanner,
    rule_id,
    file,
    start_line,
    end_line,
    ecosystem,
    package,
    installed_version,
):
    identity = [
        engagement_id,
        scanner,
        rule_id,
        file,
        start_line,
        end_line,
        ecosystem,
        package,
        installed_version,
    ]

    encoded = json.dumps(
        identity,
        separators=(",", ":"),
        ensure_ascii=True,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def make_candidate(
    engagement_id,
    *,
    scanner,
    category,
    rule_id,
    file,
    report_sha256,
    remediation,
    start_line=None,
    end_line=None,
    severity="unrated",
    scanner_severity=None,
    ecosystem=None,
    package=None,
    installed_version=None,
    fixed_version=None,
):
    fingerprint = candidate_fingerprint(
        engagement_id,
        scanner,
        rule_id,
        file,
        start_line,
        end_line,
        ecosystem,
        package,
        installed_version,
    )

    return FindingCandidate(
        fingerprint=fingerprint,
        scanner=scanner,
        category=category,
        rule_id=rule_id,
        file=file,
        start_line=start_line,
        end_line=end_line,
        severity=severity,
        scanner_severity=scanner_severity,
        ecosystem=ecosystem,
        package=package,
        installed_version=installed_version,
        fixed_version=fixed_version,
        evidence_file=report_name(scanner),
        evidence_sha256=report_sha256,
        remediation=remediation,
    )


def dependency_severity(value):
    normalized = value.lower()

    if normalized in {
        "critical", "high", "medium", "low", "unknown"
    }:
        return normalized

    return "unknown"


def normalize_candidates(
    engagement_id,
    opengrep,
    trivy,
    gitleaks,
):
    if (
        opengrep.finding_count != len(opengrep.locations)
        or trivy.vulnerability_count != len(trivy.findings)
        or gitleaks.finding_count != len(gitleaks.findings)
    ):
        raise NormalizationRejected(
            "Scanner finding count mismatch."
        )

    candidates = []

    for location in opengrep.locations:
        candidates.append(make_candidate(
            engagement_id,
            scanner="opengrep",
            category="sast",
            rule_id=location.rule,
            file=location.file,
            start_line=location.start_line,
            end_line=location.end_line,
            scanner_severity=location.severity,
            report_sha256=opengrep.report_sha256,
            remediation=(
                "Review the reported rule and source location. "
                "Validate the weakness and applicable fix "
                "before remediation."
            ),
        ))

    for finding in trivy.findings:
        remediation = (
            "Review the advisory and upgrade to a compatible "
            "supported fixed release, when available. "
            "Retest affected application functionality."
        )

        if not finding.fixed_version:
            remediation = (
                "Review the advisory for available mitigation, "
                "dependency replacement, or a supported upgrade."
            )

        candidates.append(make_candidate(
            engagement_id,
            scanner="trivy",
            category="dependency",
            rule_id=finding.advisory,
            file=finding.target,
            severity=dependency_severity(finding.severity),
            scanner_severity=finding.severity,
            ecosystem=finding.ecosystem,
            package=finding.package,
            installed_version=finding.installed_version,
            fixed_version=finding.fixed_version,
            report_sha256=trivy.report_sha256,
            remediation=remediation,
        ))

    for finding in gitleaks.findings:
        candidates.append(make_candidate(
            engagement_id,
            scanner="gitleaks",
            category="secret",
            rule_id=finding.rule,
            file=finding.file,
            start_line=finding.start_line,
            end_line=finding.end_line,
            report_sha256=gitleaks.report_sha256,
            remediation=(
                "Validate whether the credential is genuine. "
                "If exposed, revoke or rotate it and remove "
                "the exposure through approved procedures."
            ),
        ))

    unique = {}

    for candidate in candidates:
        previous = unique.get(candidate.fingerprint)

        if previous is not None and previous != candidate:
            raise NormalizationRejected(
                "Conflicting duplicate candidate."
            )

        unique[candidate.fingerprint] = candidate

    return tuple(
        sorted(
            unique.values(),
            key=lambda item: item.fingerprint,
        )
    )


def verify_report_binding(scanner, entry, report):
    evidence = entry["report"]

    if (
        evidence["file"] != report_name(scanner)
        or evidence["sha256"] != report.report_sha256
    ):
        raise NormalizationRejected(
            "Scanner report evidence mismatch."
        )


def normalize_completed_findings(db, job_id):
    job = db.get(AssessmentJob, str(job_id))

    if job is None or job.status != "completed":
        raise NormalizationRejected(
            "Completed assessment required."
        )

    if not job.evidence_manifest_sha256:
        raise NormalizationRejected(
            "Assessment evidence is unavailable."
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

    expected_identity = {
        "job_id": job.id,
        "engagement_id": job.engagement_id,
        "snapshot_id": job.snapshot_id,
        "approval_id": job.approval_id,
        "worker_id": job.worker_id,
        "scope_digest": job.scope_digest,
        "coverage_status": job.coverage_status,
    }

    for name, value in expected_identity.items():
        if manifest.get(name) != value:
            raise NormalizationRejected(
                "Assessment evidence identity mismatch."
            )

    if len(manifest["artifacts"]) != job.evidence_artifact_count:
        raise NormalizationRejected(
            "Assessment artifact count mismatch."
        )

    snapshot = db.get(SourceSnapshot, job.snapshot_id)

    if (
        snapshot is None
        or snapshot.engagement_id != job.engagement_id
        or snapshot.git_commit != manifest["git_commit"]
        or snapshot.archive_sha256 != manifest["archive_sha256"]
    ):
        raise NormalizationRejected(
            "Source snapshot identity mismatch."
        )

    source = workspace / "source"

    scans = {
        entry["scanner"]: entry
        for entry in manifest["scanners"]
    }

    opengrep = validate_opengrep_report(
        workspace / report_name("opengrep"),
        source,
    )

    verify_report_binding(
        "opengrep", scans["opengrep"], opengrep
    )

    trivy = validate_trivy_report(
        workspace / report_name("trivy"),
        source,
    )

    verify_report_binding(
        "trivy", scans["trivy"], trivy
    )

    gitleaks = validate_gitleaks_report(
        workspace / report_name("gitleaks"),
        source,
        scans["gitleaks"]["exit_code"],
    )

    verify_report_binding(
        "gitleaks", scans["gitleaks"], gitleaks
    )

    candidates = normalize_candidates(
        job.engagement_id,
        opengrep,
        trivy,
        gitleaks,
    )

    return NormalizedFindings(
        job_id=job.id,
        engagement_id=job.engagement_id,
        snapshot_id=snapshot.id,
        git_commit=snapshot.git_commit,
        manifest_sha256=job.evidence_manifest_sha256,
        coverage_status=job.coverage_status,
        raw_candidate_count=(
            opengrep.finding_count
            + trivy.vulnerability_count
            + gitleaks.finding_count
        ),
        candidates=candidates,
    )
