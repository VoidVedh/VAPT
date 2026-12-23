import hashlib
import json

import pytest

from app.services.gitleaks_adapter import (
    GitleaksExecutionError,
    validate_gitleaks_report,
)

from app.services.opengrep_adapter import (
    OpengrepExecutionError,
)


@pytest.fixture
def evidence(tmp_path):
    source = tmp_path / "source"
    source.mkdir(mode=0o700)

    (source / "sample.txt").write_text("synthetic\n")

    report = tmp_path / "gitleaks-results.json"

    data = [
        {
            "RuleID": "synthetic-rule",
            "File": "/source/sample.txt",
            "StartLine": 1,
            "EndLine": 1,
            "Secret": "REDACTED",
            "Match": "token=REDACTED",
        }
    ]

    def save(value=data):
        report.write_text(json.dumps(value))
        report.chmod(0o600)

    save()

    return source, report, data, save


def test_valid_redacted_report(evidence):
    source, report, _, _ = evidence

    result = validate_gitleaks_report(report, source, 10)

    assert result.finding_count == 1

    finding = result.findings[0]

    assert finding.rule == "synthetic-rule"
    assert finding.file == "sample.txt"
    assert finding.start_line == 1

    assert not hasattr(finding, "secret")
    assert not hasattr(finding, "match")

    assert result.report_sha256 == hashlib.sha256(
        report.read_bytes()
    ).hexdigest()


@pytest.mark.parametrize("value", [[], None])
def test_clean_report(evidence, value):
    source, report, _, save = evidence

    save(value)

    result = validate_gitleaks_report(report, source, 0)

    assert result.finding_count == 0


@pytest.mark.parametrize(
    "exit_code,has_findings",
    [
        (0, True),
        (10, False),
        (1, True),
    ],
)
def test_exit_code_mismatch(evidence, exit_code, has_findings):
    source, report, data, save = evidence

    save(data if has_findings else [])

    with pytest.raises(GitleaksExecutionError):
        validate_gitleaks_report(
            report, source, exit_code
        )


@pytest.mark.parametrize("field", ["Secret", "Match"])
def test_unredacted_report_rejected(evidence, field):
    source, report, data, save = evidence

    data[0][field] = "synthetic-unredacted-value"

    save()

    with pytest.raises(GitleaksExecutionError):
        validate_gitleaks_report(report, source, 10)


@pytest.mark.parametrize(
    "filename",
    [
        "/etc/passwd",
        "../sample.txt",
        "/source/missing.txt",
        "/source/../sample.txt",
    ],
)
def test_unsafe_path_rejected(evidence, filename):
    source, report, data, save = evidence

    data[0]["File"] = filename
    save()

    with pytest.raises(
        (GitleaksExecutionError, OpengrepExecutionError)
    ):
        validate_gitleaks_report(report, source, 10)


@pytest.mark.parametrize(
    "start,end",
    [
        (0, 1),
        (2, 1),
        (True, 1),
    ],
)
def test_invalid_line_range(evidence, start, end):
    source, report, data, save = evidence

    data[0]["StartLine"] = start
    data[0]["EndLine"] = end
    save()

    with pytest.raises(GitleaksExecutionError):
        validate_gitleaks_report(report, source, 10)


def test_nonprivate_report_rejected(evidence):
    source, report, _, _ = evidence

    report.chmod(0o644)

    with pytest.raises(OpengrepExecutionError):
        validate_gitleaks_report(report, source, 10)


def test_invalid_json_rejected(evidence):
    source, report, _, _ = evidence

    report.write_text("{invalid")

    with pytest.raises(GitleaksExecutionError):
        validate_gitleaks_report(report, source, 10)


def test_invalid_rule_identifier(evidence):
    source, report, data, save = evidence

    data[0]["RuleID"] = "invalid\nrule"

    save()

    with pytest.raises(GitleaksExecutionError):
        validate_gitleaks_report(report, source, 10)
