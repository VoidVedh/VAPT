from dataclasses import asdict, replace

import pytest

from app.services.finding_normalization import (
    NormalizationRejected,
    normalize_candidates,
    verify_report_binding,
)
from app.services.opengrep_adapter import (
    FindingLocation,
    OpengrepReport,
)
from app.services.trivy_adapter import (
    DependencyFinding,
    TrivyReport,
)
from app.services.gitleaks_adapter import (
    SecretFinding,
    GitleaksReport,
)


@pytest.fixture
def reports():
    opengrep = OpengrepReport(
        finding_count=1,
        analysis_error_count=0,
        scanned_file_count=3,
        skipped_rule_count=0,
        skipped_path_count=0,
        report_sha256="a" * 64,
        locations=(
            FindingLocation(
                "fixture-rule",
                "public/index.php",
                3,
                5,
                "WARNING",
            ),
        ),
    )

    trivy = TrivyReport(
        target_count=1,
        package_count=1,
        vulnerability_count=1,
        report_sha256="b" * 64,
        findings=(
            DependencyFinding(
                "package-lock.json",
                "npm",
                "TEST-ADVISORY",
                "fixture-package",
                "1.0.0",
                "1.0.1",
                "HIGH",
            ),
        ),
    )

    gitleaks = GitleaksReport(
        finding_count=1,
        report_sha256="c" * 64,
        findings=(
            SecretFinding(
                "fixture-secret-rule",
                "config.txt",
                2,
                2,
            ),
        ),
    )

    return opengrep, trivy, gitleaks


def test_three_scanner_categories(reports):
    result = normalize_candidates("engagement-a", *reports)

    assert len(result) == 3
    assert {item.category for item in result} == {
        "sast", "dependency", "secret"
    }


def test_all_candidates_require_review(reports):
    result = normalize_candidates("engagement-a", *reports)

    assert all(
        item.review_status == "pending_review"
        for item in result
    )


def test_sast_source_location(reports):
    result = normalize_candidates("engagement-a", *reports)
    finding = next(x for x in result if x.category == "sast")

    assert finding.file == "public/index.php"
    assert finding.start_line == 3
    assert finding.end_line == 5
    assert finding.severity == "unrated"
    assert finding.scanner_severity == "WARNING"


def test_dependency_has_no_invented_line_numbers(reports):
    result = normalize_candidates("engagement-a", *reports)

    finding = next(
        x for x in result if x.category == "dependency"
    )

    assert finding.start_line is None
    assert finding.end_line is None
    assert finding.severity == "high"
    assert finding.fixed_version == "1.0.1"


def test_secret_metadata_only(reports):
    result = normalize_candidates("engagement-a", *reports)
    finding = next(x for x in result if x.category == "secret")

    data = asdict(finding)

    assert finding.severity == "unrated"
    assert finding.file == "config.txt"

    assert "secret" not in data
    assert "match" not in data
    assert "raw_secret" not in data
    assert "source_content" not in data


def test_fingerprints_are_deterministic(reports):
    first = normalize_candidates("engagement-a", *reports)
    second = normalize_candidates("engagement-a", *reports)

    assert first == second
    assert all(len(x.fingerprint) == 64 for x in first)


def test_fingerprints_are_engagement_scoped(reports):
    first = normalize_candidates("engagement-a", *reports)
    second = normalize_candidates("engagement-b", *reports)

    assert not (
        {x.fingerprint for x in first}
        & {x.fingerprint for x in second}
    )


def test_duplicate_candidates_removed(reports):
    opengrep, trivy, gitleaks = reports

    opengrep = replace(
        opengrep,
        finding_count=2,
        locations=opengrep.locations * 2,
    )

    result = normalize_candidates(
        "engagement-a", opengrep, trivy, gitleaks
    )

    assert len(result) == 3


def test_inconsistent_scanner_count_rejected(reports):
    opengrep, trivy, gitleaks = reports

    opengrep = replace(opengrep, finding_count=5)

    with pytest.raises(NormalizationRejected):
        normalize_candidates(
            "engagement-a", opengrep, trivy, gitleaks
        )


def test_report_checksum_mismatch_rejected(reports):
    opengrep, _, _ = reports

    entry = {
        "report": {
            "file": "results/opengrep/opengrep-results.json",
            "sha256": "f" * 64,
        }
    }

    with pytest.raises(NormalizationRejected):
        verify_report_binding("opengrep", entry, opengrep)


def test_report_path_mismatch_rejected(reports):
    opengrep, _, _ = reports

    entry = {
        "report": {
            "file": "unexpected.json",
            "sha256": opengrep.report_sha256,
        }
    }

    with pytest.raises(NormalizationRejected):
        verify_report_binding("opengrep", entry, opengrep)


def test_correct_report_binding_accepted(reports):
    opengrep, _, _ = reports

    entry = {
        "report": {
            "file": "results/opengrep/opengrep-results.json",
            "sha256": opengrep.report_sha256,
        }
    }

    verify_report_binding("opengrep", entry, opengrep)
