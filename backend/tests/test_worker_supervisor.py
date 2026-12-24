from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from app.services import worker_supervisor as supervisor
from app.services.scanner_process import ScannerTimeout


class TestGuard:
    __test__ = False

    def __init__(self):
        self.clean = True
        self.cleanup_failure = False

    def is_quiescent(self):
        return self.clean

    def terminate_and_confirm(self):
        if self.cleanup_failure:
            raise RuntimeError("synthetic cleanup failure")

        self.clean = True


@pytest.fixture
def harness(monkeypatch):
    calls = []
    guard = TestGuard()

    @contextmanager
    def sessions():
        yield object()

    claim = SimpleNamespace(job_id="fixture-job")

    def claim_job(db, job_id, worker_id):
        calls.append("claim")
        return claim

    def execute(*args, **kwargs):
        calls.append("execute")
        return object()

    def seal(*args):
        calls.append("seal")
        return object()

    def complete(db, ownership, **kwargs):
        assert kwargs["processes_stopped"] is True
        assert guard.is_quiescent()

        calls.append("complete")

        return SimpleNamespace(
            job_id=ownership.job_id,
            status="completed",
        )

    def fail(db, ownership, **kwargs):
        assert kwargs["processes_stopped"] is True
        assert guard.is_quiescent()

        calls.append("fail")

        return SimpleNamespace(
            job_id=ownership.job_id,
            status="failed",
            failure_code=kwargs["reason"],
        )

    def ingest(db, job_id):
        calls.append("ingest")
        return SimpleNamespace(candidate_count=5)

    monkeypatch.setattr(
        supervisor, "current_process_guard",
        lambda: guard,
    )

    for name, implementation in {
        "claim_queued_job": claim_job,
        "execute_source_assessment": execute,
        "seal_assessment_evidence": seal,
        "finalize_successful_job": complete,
        "finalize_unsuccessful_job": fail,
        "ingest_completed_findings": ingest,
    }.items():
        monkeypatch.setattr(
            supervisor,
            name,
            implementation,
        )

    def run():
        return supervisor.run_one_job(
            sessions,
            worker_id="fixture-worker",
            database_snapshot_id="fixture-db",
            job_id="fixture-job",
        )

    return run, calls, guard


def test_successful_execution_order(harness):
    run, calls, _ = harness

    result = run()

    assert result.outcome == "completed"
    assert result.candidate_count == 5

    assert calls == [
        "claim",
        "execute",
        "seal",
        "complete",
        "ingest",
    ]


def test_scanner_timeout_finalized_safely(
    harness, monkeypatch
):
    run, calls, _ = harness

    def timeout(*args, **kwargs):
        raise ScannerTimeout()

    monkeypatch.setattr(
        supervisor,
        "execute_source_assessment",
        timeout,
    )

    result = run()

    assert result.outcome == "failed"
    assert result.failure_code == "SCANNER_TIMEOUT"
    assert calls == ["claim", "fail"]


def test_surviving_process_prevents_completion(
    harness, monkeypatch
):
    run, calls, guard = harness

    def execute(*args, **kwargs):
        guard.clean = False
        return object()

    monkeypatch.setattr(
        supervisor,
        "execute_source_assessment",
        execute,
    )

    result = run()

    assert result.outcome == "failed"
    assert "complete" not in calls
    assert "fail" in calls


def test_unconfirmed_cleanup_halts_worker(
    harness, monkeypatch
):
    run, calls, guard = harness

    def execute(*args, **kwargs):
        guard.clean = False
        guard.cleanup_failure = True
        raise ScannerTimeout()

    monkeypatch.setattr(
        supervisor,
        "execute_source_assessment",
        execute,
    )

    result = run()

    assert result.outcome == "halted"
    assert (
        result.failure_code
        == "PROCESS_STOP_UNCONFIRMED"
    )

    assert "fail" not in calls
    assert "complete" not in calls


def test_ingestion_failure_preserves_completion(
    harness, monkeypatch
):
    run, calls, _ = harness

    def failed_import(*args):
        raise RuntimeError("synthetic import failure")

    monkeypatch.setattr(
        supervisor,
        "ingest_completed_findings",
        failed_import,
    )

    result = run()

    assert result.outcome == "completed_import_pending"
    assert result.job_status == "completed"
    assert "complete" in calls
    assert "fail" not in calls


def test_unclaimed_job_does_not_execute(
    harness, monkeypatch
):
    run, calls, _ = harness

    monkeypatch.setattr(
        supervisor,
        "claim_queued_job",
        lambda *args: None,
    )

    result = run()

    assert result.outcome == "not_claimed"
    assert calls == []


def test_worker_guard_required(
    harness, monkeypatch
):
    run, calls, _ = harness

    monkeypatch.setattr(
        supervisor,
        "current_process_guard",
        lambda: None,
    )

    with pytest.raises(
        supervisor.WorkerSupervisorRejected
    ):
        run()

    assert calls == []
