import hashlib
import json
import os
import re

from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

from app.services import snapshot_storage as storage

from app.services.assessment_orchestrator import (
    SCANNER_ORDER,
    ALLOWED_EXIT_CODES,
    verify_artifact,
)

from app.services.opengrep_adapter import (
    read_checked_file,
    private_directory,
)

from app.services.worker_lease import renew_worker_lease


MANIFEST_FILE = "assessment-manifest.json"

POLICY_FILES = (
    "opengrep-inputs/security-audit.yml",
    "opengrep-inputs/approved-ignore",
    "gitleaks-inputs/gitleaks-policy.toml",
    "gitleaks-inputs/approved-ignore",
)

CONFIGURATION_FILES = (
    "provenance/toolchain-baseline.json",
    "provenance/sandbox-baseline.json",
    "provenance/gitleaks-runtime.json",
    "provenance/sast-ruleset.json",
    "provenance/trivy-db-snapshot.json",
)

REQUIRED_ARTIFACTS = (
    {
        f"results/{scanner}/{scanner}-results.json"
        for scanner in SCANNER_ORDER
    }
    | {
        f"{scanner}-console.log"
        for scanner in SCANNER_ORDER
    }
    | set(POLICY_FILES)
    | set(CONFIGURATION_FILES)
)


class EvidenceError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class SealedEvidence:
    manifest_file: Path
    manifest_sha256: str
    artifact_count: int


def checksum(content):
    return hashlib.sha256(content).hexdigest()


def validate_manifest_data(workspace, data):
    if (
        not isinstance(data, dict)
        or data.get("schema_version") != 1
        or data.get("mode") != "web_source"
    ):
        raise EvidenceError("Unsupported evidence schema.")

    for field in (
        "job_id",
        "engagement_id",
        "snapshot_id",
        "approval_id",
        "worker_id",
    ):
        try:
            if str(UUID(data[field])) != data[field]:
                raise ValueError("Noncanonical identifier.")
        except (KeyError, ValueError, TypeError, AttributeError):
            raise EvidenceError("Invalid assessment identity.")

    for field in ("scope_digest", "archive_sha256"):
        if not isinstance(data.get(field), str) or not re.fullmatch(
            r"[a-f0-9]{64}", data[field]
        ):
            raise EvidenceError("Invalid assessment digest.")

    if not isinstance(data.get("git_commit"), str) or not re.fullmatch(
        r"(?:[a-f0-9]{40}|[a-f0-9]{64})", data["git_commit"]
    ):
        raise EvidenceError("Invalid source commit.")

    if (
        type(data.get("source_file_count")) is not int
        or data["source_file_count"] < 1
    ):
        raise EvidenceError("Invalid source file count.")

    private_directory(workspace / "source")
    private_directory(workspace / "results")

    if {
        entry.name for entry in (workspace / "results").iterdir()
    } != set(SCANNER_ORDER):
        raise EvidenceError("Unexpected scanner output directories.")

    root_names = {
        entry.name for entry in workspace.iterdir()
    }

    expected_names = {
        Path(filename).parts[0]
        for filename in REQUIRED_ARTIFACTS
    } | {"source"}

    if MANIFEST_FILE in root_names:
        expected_names.add(MANIFEST_FILE)

    if root_names != expected_names:
        raise EvidenceError("Unexpected assessment workspace contents.")

    scanners = data["scanners"]

    if tuple(
        item["scanner"] for item in scanners
    ) != SCANNER_ORDER:
        raise EvidenceError("Required scanners missing.")

    inventory = {}

    for entry in data["artifacts"]:
        filename = entry["file"]

        if (
            filename not in REQUIRED_ARTIFACTS
            or filename in inventory
        ):
            raise EvidenceError("Unexpected artifact inventory.")

        actual = verify_artifact(
            workspace,
            workspace / filename,
            filename,
        )

        if asdict(actual) != entry:
            raise EvidenceError("Artifact identity mismatch.")

        inventory[filename] = entry

    if set(inventory) != REQUIRED_ARTIFACTS:
        raise EvidenceError("Incomplete assessment evidence.")

    for scan in scanners:
        name = scan["scanner"]

        if (
            scan["status"] not in ("completed", "partial")
            or scan["exit_code"] not in ALLOWED_EXIT_CODES[name]
            or scan["report"] != inventory[
                f"results/{name}/{name}-results.json"
            ]
            or scan["console"] != inventory[
                f"{name}-console.log"
            ]
        ):
            raise EvidenceError(
                "Scanner evidence identity mismatch."
            )

    by_scanner = {
        scan["scanner"]: scan
        for scan in scanners
    }

    if (
        inventory["opengrep-inputs/security-audit.yml"]["sha256"]
        != by_scanner["opengrep"]["details"]["ruleset_sha256"]
        or inventory["gitleaks-inputs/gitleaks-policy.toml"]["sha256"]
        != by_scanner["gitleaks"]["details"]["policy_sha256"]
        or inventory["provenance/trivy-db-snapshot.json"]["sha256"]
        != by_scanner["trivy"]["details"]["database_manifest_sha256"]
    ):
        raise EvidenceError("Scanner configuration mismatch.")

    expected_coverage = (
        "partial"
        if any(
            scan["status"] == "partial"
            for scan in scanners
        )
        else "review_required"
    )

    if data["coverage_status"] != expected_coverage:
        raise EvidenceError("Incorrect coverage status.")

    # Reject unexpected files in assessment evidence folders.
    folders = {}

    for filename in REQUIRED_ARTIFACTS:
        relative = Path(filename)

        if relative.parent != Path("."):
            folders.setdefault(
                relative.parent, set()
            ).add(relative.name)

    for relative, expected_names in folders.items():
        directory = workspace / relative

        private_directory(directory)

        if {
            file.name for file in directory.iterdir()
        } != expected_names:
            raise EvidenceError(
                "Unexpected evidence directory contents."
            )

    return data


def verify_assessment_manifest(workspace, expected_sha256):
    private_directory(workspace)

    if not re.fullmatch(
        r"[a-f0-9]{64}", expected_sha256
    ):
        raise EvidenceError("Invalid manifest checksum.")

    filename = workspace / MANIFEST_FILE

    raw = read_checked_file(
        filename, 1024 * 1024, private=True
    )

    if checksum(raw) != expected_sha256:
        raise EvidenceError("Manifest checksum mismatch.")

    return validate_manifest_data(
        workspace,
        json.loads(raw),
    )


def seal_assessment_evidence(
    session_factory,
    claim,
    execution,
):
    workspace = (
        storage.DATA_ROOT
        / "assessment-workspaces"
        / claim.job_id
    )

    if (
        execution.job_id != claim.job_id
        or execution.engagement_id != claim.engagement_id
        or execution.snapshot_id != claim.snapshot_id
        or execution.scope_digest != claim.scope_digest
        or execution.workspace != workspace
    ):
        raise EvidenceError("Assessment ownership mismatch.")

    private_directory(workspace)

    def heartbeat():
        with session_factory() as db:
            renew_worker_lease(db, claim)

    heartbeat()

    artifacts = []

    for scan in execution.scans:
        artifacts.extend(
            [scan.report, scan.console]
        )

    artifacts.extend(execution.configuration)

    for filename in POLICY_FILES:
        artifacts.append(
            verify_artifact(
                workspace,
                workspace / filename,
                filename,
            )
        )

    data = {
        "schema_version": 1,
        "created_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "mode": "web_source",
        "job_id": execution.job_id,
        "engagement_id": execution.engagement_id,
        "approval_id": claim.approval_id,
        "worker_id": claim.worker_id,
        "snapshot_id": execution.snapshot_id,
        "git_commit": execution.git_commit,
        "archive_sha256": execution.archive_sha256,
        "scope_digest": execution.scope_digest,
        "source_file_count": execution.source_file_count,
        "coverage_status": execution.coverage_status,
        "scanners": [
            asdict(scan)
            for scan in execution.scans
        ],
        "artifacts": [
            asdict(item)
            for item in sorted(
                artifacts,
                key=lambda item: item.file,
            )
        ],
    }

    validate_manifest_data(workspace, data)

    raw = (
        json.dumps(
            data,
            indent=2,
            sort_keys=True,
            allow_nan=False,
        ) + "\n"
    ).encode("utf-8")

    filename = workspace / MANIFEST_FILE

    fd = os.open(
        filename,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        0o600,
    )

    with os.fdopen(fd, "wb") as file:
        file.write(raw)
        file.flush()
        os.fsync(file.fileno())

    directory_fd = os.open(
        workspace,
        os.O_RDONLY | os.O_DIRECTORY,
    )

    try:
        os.fsync(directory_fd)
    finally:
        os.close(directory_fd)

    digest = checksum(raw)

    verify_assessment_manifest(workspace, digest)

    heartbeat()

    return SealedEvidence(
        manifest_file=filename,
        manifest_sha256=digest,
        artifact_count=len(artifacts),
    )
