from types import SimpleNamespace

import pytest

from app.services import worker_loop as loop


@pytest.fixture
def harness(monkeypatch):
    calls = []

    monkeypatch.setattr(
        loop,
        "inspect_interrupted_jobs",
        lambda factory: (),
    )

    monkeypatch.setattr(
        loop,
        "next_queued_job",
        lambda factory: "fixture-job",
    )

    monkeypatch.setattr(
        loop,
        "verify_trivy_database",
        lambda snapshot: calls.append("database_verified"),
    )

    def execute(*args, **kwargs):
        calls.append("execute")

        return SimpleNamespace(
            outcome="completed",
            failure_code=None,
        )

    monkeypatch.setattr(
        loop, "run_one_job", execute
    )

    def run(**overrides):
        options = {
            "worker_id": "fixture-worker",
            "database_snapshot_id": "fixture-db",
            "stop_requested": lambda: False,
            "on_result": lambda result: None,
            "max_jobs": 1,
        }

        options.update(overrides)

        return loop.run_worker_loop(
            object(),
            **options,
        )

    return run, calls


def test_bounded_worker_completes_job(harness):
    run, calls = harness

    result = run()

    assert result.status == "bounded"
    assert result.jobs_processed == 1

    assert calls == [
        "database_verified",
        "execute",
    ]


def test_interrupted_job_prevents_new_execution(
    harness, monkeypatch
):
    run, calls = harness

    monkeypatch.setattr(
        loop,
        "inspect_interrupted_jobs",
        lambda factory: (
            SimpleNamespace(job_id="interrupted"),
        ),
    )

    result = run()

    assert result.status == "intervention_required"

    assert result.interrupted_job_ids == (
        "interrupted",
    )

    assert calls == []


def test_database_verification_failure_prevents_claim(
    harness, monkeypatch
):
    run, calls = harness

    def reject(snapshot):
        raise RuntimeError("synthetic database failure")

    monkeypatch.setattr(
        loop, "verify_trivy_database", reject
    )

    result = run()

    assert result.status == "halted"
    assert result.reason == "DATABASE_SNAPSHOT_NOT_READY"
    assert "execute" not in calls


def test_unconfirmed_cleanup_halts_loop(
    harness, monkeypatch
):
    run, _ = harness

    monkeypatch.setattr(
        loop,
        "run_one_job",
        lambda *args, **kwargs: SimpleNamespace(
            outcome="halted",
            failure_code="PROCESS_STOP_UNCONFIRMED",
        ),
    )

    result = run()

    assert result.status == "halted"
    assert result.reason == "PROCESS_STOP_UNCONFIRMED"


def test_import_failure_halts_loop(
    harness, monkeypatch
):
    run, _ = harness

    monkeypatch.setattr(
        loop,
        "run_one_job",
        lambda *args, **kwargs: SimpleNamespace(
            outcome="completed_import_pending",
            failure_code="FINDING_IMPORT_PENDING",
        ),
    )

    result = run()

    assert result.status == "halted"
    assert result.jobs_processed == 1


def test_graceful_stop_prevents_execution(harness):
    run, calls = harness

    result = run(stop_requested=lambda: True)

    assert result.status == "drained"
    assert result.jobs_processed == 0
    assert calls == []
