import hashlib
import json

from datetime import datetime, timedelta, timezone

import pytest

from app.services import trivy_adapter as adapter

from app.services.opengrep_adapter import (
    OpengrepExecutionError,
)


@pytest.fixture
def evidence(tmp_path):
    source = tmp_path / "source"
    source.mkdir(mode=0o700)

    (source / "package-lock.json").write_text("{}")

    report = tmp_path / "trivy-results.json"

    data = {
        "SchemaVersion": 2,
        "ArtifactType": "filesystem",
        "Results": [
            {
                "Target": "package-lock.json",
                "Type": "npm",
                "Packages": [{"Name": "synthetic"}],
                "Vulnerabilities": [
                    {
                        "VulnerabilityID": "TEST-001",
                        "PkgName": "synthetic",
                        "InstalledVersion": "1.0.0",
                        "FixedVersion": "1.0.1",
                        "Severity": "HIGH",
                    }
                ],
            }
        ],
    }

    def save():
        report.write_text(json.dumps(data))
        report.chmod(0o600)

    save()

    return source, report, data, save


def test_valid_dependency_report(evidence):
    source, report, _, _ = evidence

    result = adapter.validate_trivy_report(report, source)

    assert result.target_count == 1
    assert result.package_count == 1
    assert result.vulnerability_count == 1

    finding = result.findings[0]

    assert finding.target == "package-lock.json"
    assert finding.package == "synthetic"
    assert finding.fixed_version == "1.0.1"

    assert result.report_sha256 == hashlib.sha256(
        report.read_bytes()
    ).hexdigest()


def test_no_dependency_results(evidence):
    source, report, data, save = evidence

    data.pop("Results")
    save()

    result = adapter.validate_trivy_report(report, source)

    assert result.target_count == 0
    assert result.package_count == 0
    assert result.vulnerability_count == 0


def test_missing_fixed_version(evidence):
    source, report, data, save = evidence

    data["Results"][0]["Vulnerabilities"][0].pop(
        "FixedVersion"
    )

    save()

    result = adapter.validate_trivy_report(report, source)

    assert result.findings[0].fixed_version is None


@pytest.mark.parametrize(
    "target",
    [
        "/etc/passwd",
        "../package-lock.json",
        "missing-lock.json",
        "/source/../package-lock.json",
    ],
)
def test_invalid_target(evidence, target):
    source, report, data, save = evidence

    data["Results"][0]["Target"] = target
    save()

    with pytest.raises(
        (adapter.TrivyExecutionError, OpengrepExecutionError)
    ):
        adapter.validate_trivy_report(report, source)


def test_invalid_report_collection(evidence):
    source, report, data, save = evidence

    data["Results"] = "invalid"
    save()

    with pytest.raises(adapter.TrivyExecutionError):
        adapter.validate_trivy_report(report, source)


def test_nonprivate_report_rejected(evidence):
    source, report, _, _ = evidence

    report.chmod(0o644)

    with pytest.raises(OpengrepExecutionError):
        adapter.validate_trivy_report(report, source)


@pytest.fixture
def database_fixture(tmp_path, monkeypatch):
    root = tmp_path / "snapshots"
    root.mkdir(mode=0o700)

    monkeypatch.setattr(adapter, "DB_ROOT", root)

    def create(age_hours=1):
        directory = root / "db-synthetic"
        directory.mkdir(mode=0o700)

        db = directory / "db"
        db.mkdir(mode=0o700)

        now = datetime.now(timezone.utc)
        updated = now - timedelta(hours=age_hours)

        metadata = {
            "Version": 2,
            "UpdatedAt": updated.isoformat(),
            "NextUpdate": (
                updated + timedelta(hours=24)
            ).isoformat(),
            "DownloadedAt": now.isoformat(),
        }

        artifacts = {
            "db/trivy.db": b"fake-db",
            "db/metadata.json": json.dumps(
                metadata
            ).encode(),
        }

        manifest = {
            "schema_version": 1,
            "scanner": "trivy",
            "database_version": 2,
            "updated_at": metadata["UpdatedAt"],
            "next_update": metadata["NextUpdate"],
            "downloaded_at": metadata["DownloadedAt"],
            "artifacts": {},
        }

        for name, content in artifacts.items():
            file = directory / name

            file.write_bytes(content)
            file.chmod(0o600)

            manifest["artifacts"][name] = {
                "size_bytes": len(content),
                "sha256": hashlib.sha256(
                    content
                ).hexdigest(),
            }

        file = directory / "snapshot.json"

        file.write_text(json.dumps(manifest))
        file.chmod(0o600)

        return directory

    return create


def test_valid_database(database_fixture):
    database_fixture()

    database = adapter.verify_trivy_database(
        "db-synthetic"
    )

    assert database.database_sha256 == hashlib.sha256(
        b"fake-db"
    ).hexdigest()


def test_database_tampering(database_fixture):
    directory = database_fixture()

    (directory / "db/trivy.db").write_bytes(
        b"changed"
    )

    with pytest.raises(adapter.TrivyExecutionError):
        adapter.verify_trivy_database("db-synthetic")


def test_expired_database(database_fixture):
    database_fixture(age_hours=49)

    with pytest.raises(adapter.TrivyExecutionError):
        adapter.verify_trivy_database("db-synthetic")


@pytest.mark.parametrize(
    "snapshot_id",
    [
        "../database",
        "/tmp/database",
        "",
    ],
)
def test_invalid_database_id(snapshot_id):
    with pytest.raises(adapter.TrivyExecutionError):
        adapter.verify_trivy_database(snapshot_id)
