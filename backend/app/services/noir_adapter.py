import hashlib
import time

from dataclasses import dataclass
from pathlib import Path

from app.services import snapshot_storage

from app.services.scanner_runtime import (
    ScannerRuntimeError,
    read_bounded_json,
    verify_noir_runtime,
)

from app.services.scanner_process import (
    run_monitored_process,
)

from app.services.source_extraction import (
    private_directory,
)

from app.services.worker_claim import JobClaim

from app.services.worker_lease import (
    renew_worker_lease,
)

from app.services.worker_preflight import PreparedSource


MAX_REPORT_BYTES = 16 * 1024 * 1024
NOIR_TIMEOUT_SECONDS = 60


class NoirExecutionError(Exception):
    """Noir failed to produce an acceptable scanner report."""


@dataclass(frozen=True, slots=True)
class NoirResult:
    scanner: str
    status: str
    exit_code: int
    endpoint_count: int
    analysis_error_count: int
    snapshot_id: str
    git_commit: str
    report_sha256: str
    report_file: Path
    console_file: Path
    duration_ms: int


def noir_command(runtime, source, output):
    return [
        str(runtime.prlimit),

        "--fsize=16777216:16777216",
        "--cpu=60:60",
        "--nofile=256:256",
        "--",

        str(runtime.bwrap),

        "--unshare-all",
        "--unshare-user",
        "--disable-userns",
        "--die-with-parent",
        "--new-session",
        "--cap-drop", "ALL",

        "--ro-bind", str(runtime.noir), "/noir",
        "--ro-bind", str(source), "/source",
        "--bind", str(output), "/output",

        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",

        "--dir", "/home",
        "--dir", "/home/scanner",

        "--chdir", "/tmp",

        "--clearenv",
        "--setenv", "HOME", "/home/scanner",
        "--setenv", "PATH", "/",
        "--setenv", "TMPDIR", "/tmp",
        "--setenv", "NO_COLOR", "1",

        "--",

        "/noir",
        "scan",
        "/source",
        "-f", "json",
        "-o", "/output/noir-results.json",
        "--no-color",
        "--no-spinner",
        "--strict",
    ]


def validate_noir_report(report_file):
    try:
        report = read_bounded_json(
            report_file,
            MAX_REPORT_BYTES,
            private=True,
        )

        if not isinstance(report, dict):
            raise NoirExecutionError(
                "Invalid Noir report."
            )

        endpoints = report.get("endpoints")
        errors = report.get("errors")

        if (
            not isinstance(endpoints, list)
            or not isinstance(errors, list)
        ):
            raise NoirExecutionError(
                "Required Noir report structures are missing."
            )

        for endpoint in endpoints:
            if (
                not isinstance(endpoint, dict)
                or not isinstance(
                    endpoint.get("method"),
                    str,
                )
                or not isinstance(
                    endpoint.get("url"),
                    str,
                )
            ):
                raise NoirExecutionError(
                    "Invalid Noir endpoint record."
                )

        return len(endpoints), len(errors)

    except (
        OSError,
        ValueError,
        ScannerRuntimeError,
    ) as error:
        raise NoirExecutionError(
            "Noir report validation failed."
        ) from error


def run_noir(session_factory, claim, prepared):
    if not isinstance(claim, JobClaim):
        raise TypeError(
            "Valid worker ownership is required."
        )

    if not isinstance(prepared, PreparedSource):
        raise TypeError(
            "Verified source preparation is required."
        )

    source = prepared.source

    expected_workspace = (
        snapshot_storage.DATA_ROOT
        / "assessment-workspaces"
        / claim.job_id
    )

    if (
        source.job_id != claim.job_id
        or source.snapshot_id != claim.snapshot_id
        or prepared.lease.job_id != claim.job_id
        or source.workspace != expected_workspace
        or source.source_directory
        != expected_workspace / "source"
    ):
        raise NoirExecutionError(
            "Prepared source does not belong to this job."
        )

    private_directory(
        expected_workspace.parent
    )

    private_directory(
        expected_workspace
    )

    private_directory(
        source.source_directory
    )

    runtime = verify_noir_runtime()

    results = expected_workspace / "results"

    results.mkdir(
        mode=0o700,
        exist_ok=True,
    )

    private_directory(results)

    output = results / "noir"

    output.mkdir(
        mode=0o700,
        exist_ok=False,
    )

    console = expected_workspace / "noir-console.log"

    report_file = output / "noir-results.json"

    def heartbeat():
        with session_factory() as db:
            return renew_worker_lease(
                db,
                claim,
            )

    started = time.monotonic()

    exit_code = run_monitored_process(
        noir_command(
            runtime,
            source.source_directory,
            output,
        ),
        working_directory=expected_workspace,
        log_file=console,
        heartbeat=heartbeat,
        timeout_seconds=NOIR_TIMEOUT_SECONDS,
        heartbeat_seconds=5,
    )

    duration_ms = int(
        (time.monotonic() - started) * 1000
    )

    if exit_code not in (0, 2):
        raise NoirExecutionError(
            f"Noir execution failed with exit code {exit_code}."
        )

    if verify_noir_runtime() != runtime:
        raise ScannerRuntimeError(
            "Scanner runtime changed during assessment."
        )

    endpoint_count, error_count = validate_noir_report(
        report_file
    )

    status = (
        "partial"
        if exit_code == 2 or error_count > 0
        else "completed"
    )

    report_digest = hashlib.sha256(
        report_file.read_bytes()
    ).hexdigest()

    return NoirResult(
        scanner="noir",
        status=status,
        exit_code=exit_code,
        endpoint_count=endpoint_count,
        analysis_error_count=error_count,
        snapshot_id=source.snapshot_id,
        git_commit=source.git_commit,
        report_sha256=report_digest,
        report_file=report_file,
        console_file=console,
        duration_ms=duration_ms,
    )
