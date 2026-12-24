import hashlib
import json

from datetime import datetime, timezone
from uuid import uuid4

import pytest

from app.services.assessment_evidence import (
    EvidenceError,
    REQUIRED_ARTIFACTS,
    verify_assessment_manifest,
)

from app.services.assessment_orchestrator import (
    SCANNER_ORDER,
    AssessmentExecutionError,
)

from app.services.opengrep_adapter import (
    OpengrepExecutionError,
)


REJECTED = (
    EvidenceError,
    AssessmentExecutionError,
    OpengrepExecutionError,
    OSError,
)


@pytest.fixture
def sealed(tmp_path):
    workspace = tmp_path / "workspace"

    workspace.mkdir(mode=0o700)

    (workspace / "source").mkdir(mode=0o700)

    artifacts = {}

    for name in sorted(REQUIRED_ARTIFACTS):
        file = workspace / name

        file.parent.mkdir(
            mode=0o700,
            parents=True,
            exist_ok=True,
        )

        for parent in file.parents:
            if parent == workspace:
                break

            parent.chmod(0o700)

        content = name.encode()

        file.write_bytes(content)
        file.chmod(0o600)

        artifacts[name] = {
            "file": name,
            "size_bytes": len(content),
            "sha256": hashlib.sha256(
                content
            ).hexdigest(),
        }

    scanners = []

    for name in SCANNER_ORDER:
        scanners.append({
            "scanner": name,
            "status": "completed",
            "exit_code": 0,
            "duration_ms": 1,
            "report": artifacts[
                f"results/{name}/{name}-results.json"
            ],
            "console": artifacts[
                f"{name}-console.log"
            ],
            "details": {},
        })

    scanners[1]["details"]["ruleset_sha256"] = artifacts[
        "opengrep-inputs/security-audit.yml"
    ]["sha256"]

    scanners[2]["details"]["database_manifest_sha256"] = artifacts[
        "provenance/trivy-db-snapshot.json"
    ]["sha256"]

    scanners[3]["details"]["policy_sha256"] = artifacts[
        "gitleaks-inputs/gitleaks-policy.toml"
    ]["sha256"]

    data = {
        "schema_version": 1,
        "mode": "web_source",
        "created_utc": datetime.now(
            timezone.utc
        ).isoformat(),
        "job_id": str(uuid4()),
        "engagement_id": str(uuid4()),
        "snapshot_id": str(uuid4()),
        "approval_id": str(uuid4()),
        "worker_id": str(uuid4()),
        "git_commit": "a" * 40,
        "archive_sha256": "b" * 64,
        "scope_digest": "c" * 64,
        "source_file_count": 1,
        "coverage_status": "review_required",
        "scanners": scanners,
        "artifacts": list(artifacts.values()),
    }

    def save():
        raw = json.dumps(data).encode()

        file = workspace / "assessment-manifest.json"

        file.write_bytes(raw)
        file.chmod(0o600)

        return hashlib.sha256(raw).hexdigest()

    digest = save()

    return workspace, data, digest, save


def test_valid_evidence(sealed):
    workspace, data, digest, _ = sealed

    result = verify_assessment_manifest(
        workspace, digest
    )

    assert result["job_id"] == data["job_id"]
    assert len(result["artifacts"]) == 17


def test_modified_manifest_rejected(sealed):
    workspace, _, digest, _ = sealed

    file = workspace / "assessment-manifest.json"

    file.write_bytes(file.read_bytes() + b"\n")

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, digest)


def test_modified_report_rejected(sealed):
    workspace, _, digest, _ = sealed

    file = workspace / "results/noir/noir-results.json"

    file.write_bytes(b"X" * file.stat().st_size)

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, digest)


def test_missing_report_rejected(sealed):
    workspace, _, digest, _ = sealed

    (workspace / "results/noir/noir-results.json").unlink()

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, digest)


def test_unexpected_result_directory(sealed):
    workspace, _, digest, _ = sealed

    (workspace / "results/unexpected").mkdir(mode=0o700)

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, digest)


def test_unexpected_workspace_file(sealed):
    workspace, _, digest, _ = sealed

    (workspace / "unexpected.txt").write_text("unexpected")

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, digest)


def test_symlink_rejected(sealed):
    workspace, _, digest, _ = sealed

    file = workspace / "results/noir/noir-results.json"

    file.unlink()

    file.symlink_to(workspace / "noir-console.log")

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, digest)


def test_duplicate_artifact_rejected(sealed):
    workspace, data, _, save = sealed

    data["artifacts"].append(data["artifacts"][0].copy())

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, save())


def test_unknown_artifact_path_rejected(sealed):
    workspace, data, _, save = sealed

    data["artifacts"][0]["file"] = "../unexpected.json"

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, save())


def test_scanner_order_rejected(sealed):
    workspace, data, _, save = sealed

    data["scanners"].reverse()

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, save())


def test_policy_digest_mismatch_rejected(sealed):
    workspace, data, _, save = sealed

    data["scanners"][1]["details"]["ruleset_sha256"] = "0" * 64

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, save())


def test_incorrect_coverage_rejected(sealed):
    workspace, data, _, save = sealed

    data["coverage_status"] = "complete"

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, save())


def test_missing_approval_identity_rejected(sealed):
    workspace, data, _, save = sealed

    data.pop("approval_id")

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, save())


def test_invalid_scope_digest_rejected(sealed):
    workspace, data, _, save = sealed

    data["scope_digest"] = "invalid"

    with pytest.raises(REJECTED):
        verify_assessment_manifest(workspace, save())
