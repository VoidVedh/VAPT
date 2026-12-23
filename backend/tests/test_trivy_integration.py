import hashlib
import os
import shutil
import subprocess

import pytest

from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob
from app.services.scanner_runtime import ROOT
from app.services.trivy_adapter import run_trivy
from app.services.worker_preflight import prepare_claimed_source

from test_assessment_jobs import (
    lab,
    job_lab,
    approved_job_lab,
    submit,
)

from test_worker_claim import claim


pytestmark = pytest.mark.skipif(
    os.environ.get("VAPT_RUN_TRIVY_INTEGRATION") != "1",
    reason="Requires approved Trivy runtime and database.",
)


@pytest.fixture
def repository(tmp_path):
    repo = tmp_path / "synthetic-dependency-repo"
    repo.mkdir(mode=0o700)

    fixtures = ROOT / "06-tests/fixtures/trivy/positive"

    for name in ("package.json", "package-lock.json"):
        shutil.copyfile(fixtures / name, repo / name)

    def git(*arguments):
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "-c", "core.hooksPath=/dev/null",
                "-c", "user.name=VAPT Test",
                "-c", "user.email=test@example.invalid",
                *arguments,
            ],
            check=True,
            capture_output=True,
            timeout=15,
        )

    git("init", "--quiet")
    git("add", "--", "package.json", "package-lock.json")
    git(
        "commit",
        "--quiet",
        "--no-gpg-sign",
        "-m",
        "Synthetic dependency fixture",
    )

    return repo


def test_real_trivy_worker_pipeline(approved_job_lab):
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

    result = run_trivy(
        session_factory,
        ownership,
        prepared,
        database_snapshot_id=os.environ[
            "VAPT_TRIVY_DB_SNAPSHOT"
        ],
    )

    report = result.report

    assert result.scanner == "trivy"
    assert result.exit_code == 0
    assert result.status == "completed"

    assert result.snapshot_id == ownership.snapshot_id
    assert result.git_commit == prepared.source.git_commit

    assert report.target_count >= 1
    assert report.package_count >= 1

    assert any(
        finding.advisory == "CVE-2021-23337"
        and finding.package == "lodash"
        and finding.target == "package-lock.json"
        for finding in report.findings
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
    print("[PASS] Offline Trivy worker executed.")
    print("[PASS] Expected dependency advisory detected.")
    print("[PASS] Database integrity verified.")
    print("[PASS] Report checksum verified.")
    print("[PASS] Assessment not prematurely completed.")

    print("Packages:", report.package_count)
    print("Vulnerability entries:", report.vulnerability_count)
