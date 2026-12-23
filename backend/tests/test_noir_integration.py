import hashlib
import json
import os
import subprocess

import pytest

from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob
from app.services.noir_adapter import run_noir
from app.services.worker_preflight import prepare_claimed_source

from test_assessment_jobs import (
    lab,
    job_lab,
    approved_job_lab,
    submit,
)

from test_worker_claim import claim


pytestmark = pytest.mark.skipif(
    os.environ.get("VAPT_RUN_NOIR_INTEGRATION") != "1",
    reason="Requires the approved local Noir sandbox runtime.",
)


@pytest.fixture
def repository(tmp_path):
    repo = tmp_path / "synthetic-php-repository"
    repo.mkdir(mode=0o700)

    public = repo / "public"
    public.mkdir()

    (public / "index.php").write_text(
        '<?php\n'
        'header("Content-Type: application/json");\n'
        'echo json_encode(["status" => "ok"]);\n',
        encoding="utf-8",
    )

    def git(*arguments):
        subprocess.run(
            [
                "git",
                "-C",
                str(repo),
                "-c",
                "core.hooksPath=/dev/null",
                "-c",
                "user.name=VAPT Integration Test",
                "-c",
                "user.email=test@example.invalid",
                *arguments,
            ],
            check=True,
            capture_output=True,
            timeout=15,
        )

    git("init", "--quiet")
    git("add", "--", "public/index.php")
    git(
        "commit",
        "--quiet",
        "--no-gpg-sign",
        "-m",
        "Create synthetic PHP fixture",
    )

    return repo


def test_real_noir_worker_pipeline(approved_job_lab):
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

    result = run_noir(
        session_factory,
        ownership,
        prepared,
    )

    assert result.scanner == "noir"
    assert result.status == "completed"
    assert result.exit_code == 0

    assert result.endpoint_count >= 1
    assert result.analysis_error_count == 0

    assert result.snapshot_id == ownership.snapshot_id
    assert result.git_commit == prepared.source.git_commit

    report_bytes = result.report_file.read_bytes()

    assert hashlib.sha256(
        report_bytes
    ).hexdigest() == result.report_sha256

    report = json.loads(report_bytes)

    expected_endpoint = any(
        endpoint["method"] == "GET"
        and endpoint["url"] == "/index.php"
        and any(
            position.get("path")
            == "/source/public/index.php"
            for position in endpoint.get(
                "details", {}
            ).get("code_paths", [])
        )
        for endpoint in report["endpoints"]
    )

    assert expected_endpoint

    assert result.report_file.stat().st_mode & 0o077 == 0

    with session_factory() as db:
        stored_job = db.get(
            AssessmentJob,
            ownership.job_id,
        )

        assert stored_job.status == "running"

    print("\n[PASS] Approved source snapshot extracted.")
    print("[PASS] Actual sandboxed Noir execution completed.")
    print("[PASS] Endpoint mapped to source file.")
    print("[PASS] Report checksum verified.")
    print("[PASS] Private report permissions verified.")
    print("[PASS] Assessment job not prematurely completed.")
    print("Endpoints:", result.endpoint_count)
    print("Analysis errors:", result.analysis_error_count)
