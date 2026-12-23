import hashlib
import os

import pytest

from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob

from app.services.opengrep_adapter import (
    run_opengrep,
    verify_opengrep_runtime,
)

from app.services.worker_preflight import (
    prepare_claimed_source,
)

from test_assessment_jobs import (
    lab,
    job_lab,
    approved_job_lab,
    submit,
)

from test_noir_integration import repository
from test_worker_claim import claim


pytestmark = pytest.mark.skipif(
    os.environ.get("VAPT_RUN_OPENGREP_INTEGRATION") != "1",
    reason="Requires approved local Opengrep runtime.",
)


def test_real_opengrep_worker_pipeline(approved_job_lab):
    lab, staged = approved_job_lab

    response = submit(approved_job_lab)

    assert response.status_code == 201, response.text

    job = response.json()["data"]
    ownership = claim(lab, job["id"])

    assert ownership is not None

    def session_factory():
        return Session(lab["engine"])

    prepared = prepare_claimed_source(
        session_factory,
        ownership,
    )

    result = run_opengrep(
        session_factory,
        ownership,
        prepared,
    )

    report = result.report

    assert result.scanner == "opengrep"
    assert result.exit_code == 0

    assert report.scanned_file_count >= 1
    assert report.analysis_error_count == 0

    assert result.snapshot_id == ownership.snapshot_id
    assert result.git_commit == prepared.source.git_commit

    assert result.ruleset_sha256 == (
        verify_opengrep_runtime().ruleset_sha256
    )

    assert hashlib.sha256(
        result.report_file.read_bytes()
    ).hexdigest() == report.report_sha256

    assert result.report_file.stat().st_mode & 0o077 == 0

    with session_factory() as db:
        stored_job = db.get(
            AssessmentJob,
            ownership.job_id,
        )

        assert stored_job.status == "running"

    print("\n[PASS] Authorized source snapshot prepared.")
    print("[PASS] Actual sandboxed Opengrep executed.")
    print("[PASS] Approved ruleset integrity verified.")
    print("[PASS] Report checksum verified.")
    print("[PASS] Private evidence permissions verified.")
    print("[PASS] Assessment job not prematurely completed.")

    print("Scanner status:", result.status)
    print("Scanned files:", report.scanned_file_count)
    print("Findings:", report.finding_count)
    print("Analysis errors:", report.analysis_error_count)
