import subprocess
import time

from dataclasses import replace

import pytest

from sqlalchemy.orm import Session

from app.models.assessment_job import AssessmentJob
from app.models.source_snapshot import SourceSnapshot

from app.services import worker_preflight

from app.services.worker_preflight import (
    prepare_claimed_source,
)

from app.services.worker_lease import LeaseRejected

from app.services.worker_claim import WorkerQueueBusy

from app.services.source_extraction import (
    SourceExtractionError,
)

if __package__:
    from .test_assessment_jobs import (
        lab, repository, job_lab,
        approved_job_lab, revise, storage,
    )
    from .test_job_cancellation import queued_job
    from .test_worker_lease import claimed_job
    from .test_snapshot_binding import tamper_archive
    from .test_source_extraction import workspace_path
else:
    from test_assessment_jobs import (
        lab, repository, job_lab,
        approved_job_lab, revise, storage,
    )
    from test_job_cancellation import queued_job
    from test_worker_lease import claimed_job
    from test_snapshot_binding import tamper_archive
    from test_source_extraction import workspace_path


def prepare(claimed_job, ownership=None):
    lab, _, _, original_claim = claimed_job

    return prepare_claimed_source(
        lambda: Session(lab["engine"]),
        ownership or original_claim,
    )


def test_preflight_prepares_source_without_execution(
    claimed_job,
    monkeypatch,
):
    _, staged, original, ownership = claimed_job

    def deny_process(*args, **kwargs):
        raise AssertionError(
            "Source preparation must not launch subprocesses."
        )

    monkeypatch.setattr(
        subprocess,
        "Popen",
        deny_process,
    )

    result = prepare(claimed_job)

    assert result.source.job_id == original["id"]

    assert (
        result.source.snapshot_id
        == staged["data"]["snapshot_id"]
    )

    assert result.lease.job_id == ownership.job_id

    assert result.source.source_directory.is_dir()
    assert result.source.file_count > 0


def test_wrong_worker_token_rejected(claimed_job):
    _, _, _, ownership = claimed_job

    invalid = replace(
        ownership,
        claim_token="invalid-token",
    )

    with pytest.raises(LeaseRejected) as error:
        prepare(
            claimed_job,
            ownership=invalid,
        )

    assert error.value.reason == "WORKER_TOKEN_INVALID"

    assert not workspace_path(
        claimed_job
    ).exists()


def test_scope_changed_before_preparation_rejected(
    claimed_job,
):
    lab, _, _, _ = claimed_job

    assert revise(lab).status_code == 200

    with pytest.raises(LeaseRejected) as error:
        prepare(claimed_job)

    assert error.value.reason == "SCOPE_CHANGED"

    assert not workspace_path(
        claimed_job
    ).exists()


def test_modified_archive_rejected(claimed_job):
    _, staged, _, _ = claimed_job

    tamper_archive(staged)

    with pytest.raises(SourceExtractionError):
        prepare(claimed_job)

    assert not workspace_path(
        claimed_job
    ).exists()


def test_scope_change_during_extraction_cleans_workspace(
    claimed_job,
    monkeypatch,
):
    lab, _, _, _ = claimed_job

    original = worker_preflight.extract_verified_snapshot

    def changed_during_extraction(snapshot, job_id):
        result = original(
            snapshot,
            job_id,
        )

        assert revise(lab).status_code == 200

        return result

    monkeypatch.setattr(
        worker_preflight,
        "extract_verified_snapshot",
        changed_during_extraction,
    )

    with pytest.raises(LeaseRejected) as error:
        prepare(claimed_job)

    assert error.value.reason == "SCOPE_CHANGED"

    assert not workspace_path(
        claimed_job
    ).exists()


def test_expired_lease_during_extraction_cleans_workspace(
    claimed_job,
    monkeypatch,
):
    lab, _, original_job, _ = claimed_job

    original = worker_preflight.extract_verified_snapshot

    def expire_during_extraction(snapshot, job_id):
        result = original(
            snapshot,
            job_id,
        )

        with Session(lab["engine"]) as db:
            job = db.get(
                AssessmentJob,
                original_job["id"],
            )

            job.lease_expires_at = int(time.time()) - 1

            db.commit()

        return result

    monkeypatch.setattr(
        worker_preflight,
        "extract_verified_snapshot",
        expire_during_extraction,
    )

    with pytest.raises(LeaseRejected) as error:
        prepare(claimed_job)

    assert error.value.reason == "WORKER_LEASE_EXPIRED"

    assert not workspace_path(
        claimed_job
    ).exists()


def test_prepared_source_identity_mismatch_rejected(
    claimed_job,
    monkeypatch,
):
    original = worker_preflight.extract_verified_snapshot

    def incorrect_identity(snapshot, job_id):
        result = original(
            snapshot,
            job_id,
        )

        return replace(
            result,
            git_commit="0" * 40,
        )

    monkeypatch.setattr(
        worker_preflight,
        "extract_verified_snapshot",
        incorrect_identity,
    )

    with pytest.raises(
        SourceExtractionError,
        match="identity mismatch",
    ):
        prepare(claimed_job)

    assert not workspace_path(
        claimed_job
    ).exists()


def test_existing_workspace_not_removed(claimed_job):
    workspace = workspace_path(
        claimed_job
    )

    workspace.parent.mkdir(
        mode=0o700,
        exist_ok=True,
    )

    workspace.mkdir(mode=0o700)

    marker = workspace / "preserve.txt"

    marker.write_text(
        "existing workspace",
        encoding="utf-8",
    )

    with pytest.raises(SourceExtractionError):
        prepare(claimed_job)

    assert marker.read_text() == "existing workspace"


def test_registered_identity_change_rejected(
    claimed_job,
):
    lab, staged, _, _ = claimed_job

    with Session(lab["engine"]) as db:
        snapshot = db.get(
            SourceSnapshot,
            staged["data"]["snapshot_id"],
        )

        snapshot.archive_sha256 = "0" * 64

        db.commit()

    with pytest.raises(LeaseRejected) as error:
        prepare(claimed_job)

    assert error.value.reason == "AUTHORIZATION_INVALID"

    assert not workspace_path(
        claimed_job
    ).exists()


def test_post_extraction_contention_allows_retry(
    claimed_job,
    monkeypatch,
):
    original = worker_preflight.renew_worker_lease

    calls = 0

    def temporarily_busy(db, ownership):
        nonlocal calls

        calls += 1

        if calls == 2:
            raise WorkerQueueBusy(
                "Synthetic contention."
            )

        return original(
            db,
            ownership,
        )

    with monkeypatch.context() as patch:
        patch.setattr(
            worker_preflight,
            "renew_worker_lease",
            temporarily_busy,
        )

        with pytest.raises(WorkerQueueBusy):
            prepare(claimed_job)

    assert not workspace_path(
        claimed_job
    ).exists()

    result = prepare(claimed_job)

    assert result.source.source_directory.is_dir()
