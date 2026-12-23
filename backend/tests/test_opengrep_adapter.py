import hashlib
import json

import pytest

from app.services.opengrep_adapter import (
    OpengrepExecutionError,
    validate_opengrep_report,
)


@pytest.fixture
def evidence(tmp_path):
    source = tmp_path / "source"
    source.mkdir(mode=0o700)

    (source / "app.js").write_text(
        "const value = 1;\n"
        "console.log(value);\n",
        encoding="utf-8",
    )

    report = tmp_path / "opengrep-results.json"

    data = {
        "version": "2.2.0",
        "results": [
            {
                "check_id": "synthetic-test-rule",
                "path": "/source/app.js",
                "start": {"line": 2},
                "end": {"line": 2},
                "extra": {"severity": "WARNING"},
            }
        ],
        "errors": [],
        "paths": {
            "scanned": ["/source/app.js"]
        },
        "skipped_rules": [],
    }

    def save():
        report.write_text(
            json.dumps(data),
            encoding="utf-8",
        )
        report.chmod(0o600)

    save()

    return source, report, data, save


def test_valid_report(evidence):
    source, report, _, _ = evidence

    result = validate_opengrep_report(report, source)

    assert result.finding_count == 1
    assert result.analysis_error_count == 0
    assert result.scanned_file_count == 1

    assert result.locations[0].file == "app.js"
    assert result.locations[0].start_line == 2

    assert result.report_sha256 == hashlib.sha256(
        report.read_bytes()
    ).hexdigest()


def test_empty_findings_allowed(evidence):
    source, report, data, save = evidence

    data["results"] = []
    save()

    result = validate_opengrep_report(report, source)

    assert result.finding_count == 0
    assert result.scanned_file_count == 1


@pytest.mark.parametrize(
    "filename",
    [
        "/etc/passwd",
        "../app.js",
        "/source/../app.js",
        "/source/missing.js",
        "/source//app.js",
        "",
        "folder\\app.js",
    ],
)
def test_invalid_source_path_rejected(evidence, filename):
    source, report, data, save = evidence

    data["results"][0]["path"] = filename
    save()

    with pytest.raises(OpengrepExecutionError):
        validate_opengrep_report(report, source)


@pytest.mark.parametrize(
    "start,end",
    [
        (0, 2),
        (-1, 2),
        (5, 2),
        ("2", 2),
        (True, 2),
    ],
)
def test_invalid_line_ranges_rejected(evidence, start, end):
    source, report, data, save = evidence

    data["results"][0]["start"]["line"] = start
    data["results"][0]["end"]["line"] = end
    save()

    with pytest.raises(OpengrepExecutionError):
        validate_opengrep_report(report, source)


def test_unscanned_finding_rejected(evidence):
    source, report, data, save = evidence

    data["paths"]["scanned"] = []
    save()

    with pytest.raises(OpengrepExecutionError):
        validate_opengrep_report(report, source)


def test_invalid_json_rejected(evidence):
    source, report, _, _ = evidence

    report.write_text("{invalid", encoding="utf-8")

    with pytest.raises(OpengrepExecutionError):
        validate_opengrep_report(report, source)


def test_nonprivate_report_rejected(evidence):
    source, report, _, _ = evidence

    report.chmod(0o644)

    with pytest.raises(OpengrepExecutionError):
        validate_opengrep_report(report, source)


def test_linked_report_rejected(evidence):
    source, report, _, _ = evidence

    linked = report.parent / "linked-report.json"
    linked.symlink_to(report)

    with pytest.raises((OSError, OpengrepExecutionError)):
        validate_opengrep_report(linked, source)


def test_linked_source_rejected(evidence):
    source, report, data, save = evidence

    linked = source / "linked.js"
    linked.symlink_to(source / "app.js")

    data["results"][0]["path"] = "/source/linked.js"
    data["paths"]["scanned"] = ["/source/linked.js"]
    save()

    with pytest.raises(OpengrepExecutionError):
        validate_opengrep_report(report, source)


def test_analysis_errors_preserved(evidence):
    source, report, data, save = evidence

    data["errors"] = [{"type": "Synthetic parsing error"}]
    save()

    result = validate_opengrep_report(report, source)

    assert result.analysis_error_count == 1
