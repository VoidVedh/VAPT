import time

import pytest

from sqlalchemy import event, select
from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement
from app.models.source_snapshot import SourceSnapshot

from app.services import snapshot_storage as storage

from app.services.assessment_evidence import SealedEvidence

from app.services.worker_complete import (
    CompletionRejected,
    finalize_successful_job,
)

from app.services.worker_lease import LeaseRejected

from test_assessment_jobs import (
    lab,
    repository,
    job_lab,
    approved_job_lab,
)

from test_job_cancellation import queued_job
from test_worker_lease import claimed_job

from test_assessment_evidence import sealed


@pytest.fixture
def completion_lab(claimed_job, sealed):
    lab, _, original, ownership = claimed_job

    workspace, data, _, save = sealed

    with Session(lab["engine"]) as db:
        snapshot = db.get(
            SourceSnapshot,
            ownership.snapshot_id,
        )

        data.update({
            "job_id": ownership.job_id,
            "engagement_id": ownership.engagement_id,
            "snapshot_id": ownership.snapshot_id,
            "approval_id": ownership.approval_id,
            "worker_id": ownership.worker_id,
            "scope_digest": ownership.scope_digest,
            "git_commit": snapshot.git_commit,
            "archive_sha256": snapshot.archive_sha256,
        })

    digest = save()

    destination = (
        storage.DATA_ROOT
        / "assessment-workspaces"
        / ownership.job_id
    )

    destination.parent.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True,
    )

    workspace.rename(destination)

    evidence = SealedEvidence(
        manifest_file=destination / "assessment-manifest.json",
        manifest_sha256=digest,
        artifact_count=17,
    )

    return lab, ownership, evidence


def complete(lab, ownership, evidence):
    with Session(lab["engine"]) as db:
        return finalize_successful_job(
            db,
            ownership,
            sealed=evidence,
            processes_stopped=True,
        )


def assert_still_running(lab, ownership):
    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            ownership.job_id,
        )

        assert job.status == "running"
        assert job.evidence_manifest_sha256 is None

        events = db.scalars(
            select(AuditEvent).where(
                AuditEvent.event_type
                == "assessment_job.completed",
                AuditEvent.engagement_id
                == ownership.engagement_id,
            )
        ).all()

        assert not events


def test_successful_completion(completion_lab):
    lab, ownership, evidence = completion_lab

    result = complete(lab, ownership, evidence)

    assert result.status == "completed"
    assert result.evidence_artifact_count == 17

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            ownership.job_id,
        )

        assert job.status == "completed"

        assert job.evidence_manifest_sha256 == (
            evidence.manifest_sha256
        )

        assert job.evidence_artifact_count == 17
        assert job.coverage_status == "review_required"
        assert job.claim_token_sha256 is None
        assert job.lease_expires_at is None
        assert job.failure_code is None

        audit = db.scalar(
            select(AuditEvent).where(
                AuditEvent.event_type
                == "assessment_job.completed",
                AuditEvent.engagement_id
                == ownership.engagement_id,
            )
        )

        assert audit is not None

        assert audit.details["manifestSha256"] == (
            evidence.manifest_sha256
        )


def test_tampered_evidence_blocks_completion(completion_lab):
    lab, ownership, evidence = completion_lab

    artifact = (
        evidence.manifest_file.parent
        / "results/noir/noir-results.json"
    )

    artifact.write_bytes(b"tampered")

    with pytest.raises(CompletionRejected):
        complete(lab, ownership, evidence)

    assert_still_running(lab, ownership)


def test_expired_lease_blocks_completion(completion_lab):
    lab, ownership, evidence = completion_lab

    with Session(lab["engine"]) as db:
        job = db.get(
            AssessmentJob,
            ownership.job_id,
        )

        job.lease_expires_at = int(time.time()) - 1
        db.commit()

    with pytest.raises(LeaseRejected):
        complete(lab, ownership, evidence)

    assert_still_running(lab, ownership)


def test_changed_scope_blocks_completion(completion_lab):
    lab, ownership, evidence = completion_lab

    with Session(lab["engine"]) as db:
        engagement = db.get(
            Engagement,
            ownership.engagement_id,
        )

        engagement.scope_digest = "0" * 64

        db.commit()

    with pytest.raises(LeaseRejected):
        complete(lab, ownership, evidence)

    assert_still_running(lab, ownership)


def test_duplicate_completion_rejected(completion_lab):
    lab, ownership, evidence = completion_lab

    complete(lab, ownership, evidence)

    with pytest.raises(LeaseRejected):
        complete(lab, ownership, evidence)


def test_completion_audit_failure_rolls_back(completion_lab):
    lab, ownership, evidence = completion_lab

    def reject_audit(session, *_):
        if any(
            isinstance(item, AuditEvent)
            and item.event_type == "assessment_job.completed"
            for item in session.new
        ):
            raise RuntimeError(
                "Synthetic audit failure"
            )

    with Session(lab["engine"]) as db:
        event.listen(db, "before_flush", reject_audit)

        with pytest.raises(
            RuntimeError,
            match="Synthetic audit failure",
        ):
            finalize_successful_job(
                db,
                ownership,
                sealed=evidence,
                processes_stopped=True,
            )

    assert_still_running(lab, ownership)
