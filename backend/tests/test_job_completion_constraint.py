import time

import pytest

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob

from test_assessment_jobs import (
    lab,
    repository,
    job_lab,
    approved_job_lab,
)

from test_job_cancellation import queued_job
from test_worker_lease import claimed_job


def test_completion_without_evidence_rejected(claimed_job):
    lab, _, original, ownership = claimed_job

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.status = "completed"
        job.finished_at = int(time.time())

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()

        job = db.get(
            AssessmentJob,
            original["id"],
        )

        assert job.status == "running"
        assert job.evidence_manifest_sha256 is None


def test_running_job_cannot_have_completion_evidence(
    claimed_job,
):
    lab, _, original, ownership = claimed_job

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            original["id"],
        )

        job.evidence_manifest_sha256 = "a" * 64
        job.evidence_artifact_count = 17
        job.coverage_status = "review_required"

        with pytest.raises(IntegrityError):
            db.commit()

        db.rollback()

        job = db.get(
            AssessmentJob,
            original["id"],
        )

        assert job.status == "running"
        assert job.evidence_manifest_sha256 is None
