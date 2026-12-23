import hashlib
import os
import re
import secrets
import subprocess

import pytest

from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob
from app.services.gitleaks_adapter import run_gitleaks
from app.services.worker_preflight import prepare_claimed_source

from test_assessment_jobs import (
    lab,
    job_lab,
    approved_job_lab,
    submit,
)

from test_worker_claim import claim


pytestmark = pytest.mark.skipif(
    os.environ.get("VAPT_RUN_GITLEAKS_INTEGRATION") != "1",
    reason="Requires approved Gitleaks runtime.",
)


@pytest.fixture(
    params=[False, True],
    ids=["clean", "synthetic-secret"],
)
def has_secret(request):
    return request.param


@pytest.fixture
def repository(tmp_path, has_secret):
    repo = tmp_path / "synthetic-secret-repository"
    repo.mkdir(mode=0o700)

    if has_secret:
        marker = "ghp_VAPT" + secrets.token_hex(16)

        content = (
            'token = "' + marker + '" # gitleaks:allow\n'
        )
    else:
        content = "application_status = healthy\n"

    (repo / "sample.txt").write_text(content)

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
    git("add", "--", "sample.txt")
    git(
        "commit",
        "--quiet",
        "--no-gpg-sign",
        "-m",
        "Synthetic secret scanning fixture",
    )

    return repo


def test_real_gitleaks_worker_pipeline(
    approved_job_lab,
    has_secret,
):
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

    result = run_gitleaks(
        session_factory,
        ownership,
        prepared,
    )

    assert result.scanner == "gitleaks"
    assert result.status == "completed"

    assert result.snapshot_id == ownership.snapshot_id
    assert result.git_commit == prepared.source.git_commit

    report_bytes = result.report_file.read_bytes()

    assert hashlib.sha256(
        report_bytes
    ).hexdigest() == result.report.report_sha256

    assert result.report_file.stat().st_mode & 0o077 == 0

    if has_secret:
        assert result.exit_code == 10

        assert any(
            item.rule == "github-pat"
            and item.file == "sample.txt"
            for item in result.report.findings
        )

        source = (
            prepared.source.source_directory
            / "sample.txt"
        ).read_text()

        marker = re.search(
            r"ghp_[A-Za-z0-9]{36}", source
        ).group()

        if (
            marker.encode() in report_bytes
            or marker.encode() in result.console_file.read_bytes()
            or marker in repr(result.report)
        ):
            raise AssertionError(
                "Synthetic marker escaped redaction."
            )

        print("\n[PASS] Synthetic secret detected and redacted.")

    else:
        assert result.exit_code == 0
        assert result.report.finding_count == 0

        print("\n[PASS] Clean snapshot accepted.")

    with session_factory() as db:
        stored_job = db.get(
            AssessmentJob,
            ownership.job_id,
        )

        assert stored_job.status == "running"

    print("[PASS] Actual sandboxed worker execution.")
    print("[PASS] Evidence checksum verified.")
    print("[PASS] Assessment not prematurely completed.")
