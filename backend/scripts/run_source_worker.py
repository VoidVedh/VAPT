import argparse
import json
import signal

from dataclasses import asdict
from uuid import UUID, uuid4

from app.database.session import SessionLocal

from app.services.worker_process_guard import (
    activate_process_guard,
)
from app.services.worker_supervisor import (
    run_one_job,
)
from app.services.worker_loop import (
    inspect_interrupted_jobs,
    run_worker_loop,
)
from app.services.scanner_runtime import (
    verify_noir_runtime,
)
from app.services.opengrep_adapter import (
    verify_opengrep_runtime,
)
from app.services.trivy_adapter import (
    verify_trivy_runtime,
    verify_trivy_database,
)
from app.services.gitleaks_adapter import (
    verify_gitleaks_runtime,
)


def main():
    parser = argparse.ArgumentParser(
        description="Authorized VAPT source assessment worker"
    )

    operation = parser.add_mutually_exclusive_group(
        required=True
    )

    operation.add_argument(
        "--check",
        action="store_true",
    )

    operation.add_argument(
        "--execute",
        action="store_true",
    )

    operation.add_argument(
        "--serve",
        action="store_true",
    )

    selection = parser.add_mutually_exclusive_group()

    selection.add_argument(
        "--job-id",
        type=UUID,
    )

    selection.add_argument(
        "--next",
        action="store_true",
    )

    parser.add_argument(
        "--worker-id",
        type=UUID,
        default=uuid4(),
    )

    parser.add_argument(
        "--database-snapshot-id",
        required=True,
    )

    parser.add_argument(
        "--poll-seconds",
        type=float,
        default=2,
    )

    parser.add_argument(
        "--max-jobs",
        type=int,
    )

    args = parser.parse_args()

    if args.serve and (args.job_id or args.next):
        parser.error(
            "--serve cannot select an individual job"
        )

    if args.max_jobs is not None:
        if not args.serve or args.max_jobs < 1:
            parser.error(
                "--max-jobs requires --serve and a positive count"
            )

    if not 0.2 <= args.poll_seconds <= 60:
        parser.error("Invalid polling interval")

    if args.execute and not (args.job_id or args.next):
        parser.error(
            "--execute requires --job-id or --next"
        )

    if args.check and (args.job_id or args.next):
        parser.error(
            "--check cannot select an assessment job"
        )

    guard = None

    try:
        guard = activate_process_guard()

        verify_noir_runtime()
        verify_opengrep_runtime()
        verify_trivy_runtime()
        verify_gitleaks_runtime()

        verify_trivy_database(
            args.database_snapshot_id
        )

        if not guard.is_quiescent():
            raise RuntimeError(
                "Worker readiness check left active processes."
            )

        if args.check:
            print(json.dumps({
                "status": "ready",
                "workerId": str(args.worker_id),
                "databaseSnapshotId":
                    args.database_snapshot_id,
                "executionEnabled": False,
            }, indent=2))

            return 0

        interrupted = inspect_interrupted_jobs(
            SessionLocal
        )

        if interrupted:
            print(json.dumps({
                "status": "intervention_required",
                "interruptedJobs": [
                    asdict(item) for item in interrupted
                ],
            }, indent=2))

            return 1

        if args.serve:
            stopping = False

            def request_stop(signum, frame):
                nonlocal stopping
                stopping = True

            signal.signal(
                signal.SIGINT, request_stop
            )

            signal.signal(
                signal.SIGTERM, request_stop
            )

            result = run_worker_loop(
                SessionLocal,
                worker_id=str(args.worker_id),
                database_snapshot_id=args.database_snapshot_id,
                stop_requested=lambda: stopping,
                on_result=lambda item: print(
                    json.dumps(asdict(item)),
                    flush=True,
                ),
                poll_seconds=args.poll_seconds,
                max_jobs=args.max_jobs,
            )

            print(json.dumps(asdict(result), indent=2))

            if result.status in {"drained", "bounded"}:
                return 0

            return 1

        result = run_one_job(
            SessionLocal,
            worker_id=str(args.worker_id),
            database_snapshot_id=args.database_snapshot_id,
            job_id=(
                str(args.job_id)
                if args.job_id
                else None
            ),
        )

        print(json.dumps(asdict(result), indent=2))

        if result.outcome in {
            "completed",
            "idle",
            "not_claimed",
        }:
            return 0

        return 1

    except (Exception, KeyboardInterrupt) as error:
        cleanup_confirmed = False

        if guard is not None:
            try:
                guard.terminate_and_confirm()
                cleanup_confirmed = guard.is_quiescent()
            except (Exception, KeyboardInterrupt):
                cleanup_confirmed = False

        print(json.dumps({
            "status": "worker_error",
            "errorType": type(error).__name__,
            "processCleanupConfirmed": cleanup_confirmed,
        }, indent=2))

        return 1


if __name__ == "__main__":
    raise SystemExit(main())
