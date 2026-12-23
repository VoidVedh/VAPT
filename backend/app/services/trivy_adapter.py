import hashlib
import json
import os
import platform
import re
import stat
import time

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from app.services import snapshot_storage as storage

from app.services.scanner_runtime import (
    ROOT,
    TOOLCHAIN_BASELINE,
    SANDBOX_BASELINE,
    executable_digest,
    read_bounded_json,
)

from app.services.opengrep_adapter import (
    read_checked_file,
    normalize_source_file,
    private_directory,
)

from app.services.scanner_process import run_monitored_process
from app.services.worker_lease import renew_worker_lease


DB_ROOT = (
    ROOT / "engagements/framework-audit"
    / "trivy-db-snapshots"
)

MAX_DB_AGE_HOURS = 48
MAX_REPORT_BYTES = 16 * 1024 * 1024
MAX_DB_BYTES = 4 * 1024**3


class TrivyExecutionError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class TrivyRuntime:
    executable: Path
    bwrap: Path
    prlimit: Path
    version: str
    executable_sha256: str
    bwrap_sha256: str
    prlimit_sha256: str


@dataclass(frozen=True, slots=True)
class DatabaseSnapshot:
    id: str
    directory: Path
    database_sha256: str
    metadata_sha256: str
    manifest_sha256: str
    updated_at: datetime
    next_update: datetime


@dataclass(frozen=True, slots=True)
class DependencyFinding:
    target: str
    ecosystem: str
    advisory: str
    package: str
    installed_version: str
    fixed_version: str | None
    severity: str


@dataclass(frozen=True, slots=True)
class TrivyReport:
    target_count: int
    package_count: int
    vulnerability_count: int
    report_sha256: str
    findings: tuple[DependencyFinding, ...]


@dataclass(frozen=True, slots=True)
class TrivyResult:
    scanner: str
    status: str
    exit_code: int
    snapshot_id: str
    git_commit: str
    database_snapshot_id: str
    database_sha256: str
    database_manifest_sha256: str
    database_refresh_due: bool
    report_file: Path
    console_file: Path
    duration_ms: int
    report: TrivyReport


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def verify_trivy_runtime():
    if (
        platform.system() != "Linux"
        or platform.machine() not in ("aarch64", "arm64")
    ):
        raise TrivyExecutionError("Unsupported platform.")

    toolchain = read_bounded_json(
        TOOLCHAIN_BASELINE, 1024 * 1024, private=True
    )

    sandbox = read_bounded_json(
        SANDBOX_BASELINE, 1024 * 1024, private=True
    )

    for baseline in (toolchain, sandbox):
        if (
            baseline.get("schema_version") != 1
            or baseline.get("platform") != platform.system()
            or baseline.get("architecture") != platform.machine()
        ):
            raise TrivyExecutionError("Runtime baseline mismatch.")

    if toolchain.get("profile") != "linux-arm64-source":
        raise TrivyExecutionError("Invalid toolchain profile.")

    tool = toolchain["tools"]["trivy"]

    executable, executable_hash = executable_digest(
        Path.home() / ".local/bin/trivy",
        tool["executable_sha256"],
    )

    bwrap, bwrap_hash = executable_digest(
        Path("/usr/bin/bwrap"),
        sandbox["tools"]["bwrap"]["executable_sha256"],
    )

    prlimit, prlimit_hash = executable_digest(
        Path("/usr/bin/prlimit"),
        sandbox["tools"]["prlimit"]["executable_sha256"],
    )

    return TrivyRuntime(
        executable,
        bwrap,
        prlimit,
        tool["version"],
        executable_hash,
        bwrap_hash,
        prlimit_hash,
    )


def verify_database_file(filename, entry):
    expected_size = entry["size_bytes"]
    expected_hash = entry["sha256"]

    if (
        type(expected_size) is not int
        or not 0 < expected_size <= MAX_DB_BYTES
        or not isinstance(expected_hash, str)
        or not re.fullmatch(r"[a-f0-9]{64}", expected_hash)
    ):
        raise TrivyExecutionError("Invalid database manifest.")

    fd = os.open(
        filename,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
    )

    digest = hashlib.sha256()
    total = 0

    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or info.st_mode & 0o077
            or info.st_size != expected_size
        ):
            raise TrivyExecutionError("Unsafe database file.")

        for chunk in iter(
            lambda: stream.read(1024 * 1024), b""
        ):
            total += len(chunk)

            if total > expected_size:
                raise TrivyExecutionError("Database size changed.")

            digest.update(chunk)

    if (
        total != expected_size
        or digest.hexdigest() != expected_hash
    ):
        raise TrivyExecutionError("Database checksum mismatch.")

    return expected_hash


def verify_trivy_database(snapshot_id):
    if (
        not isinstance(snapshot_id, str)
        or not re.fullmatch(
            r"db-[A-Za-z0-9_-]{1,64}", snapshot_id
        )
    ):
        raise TrivyExecutionError("Invalid database snapshot ID.")

    directory = DB_ROOT / snapshot_id

    for folder in (
        DB_ROOT,
        directory,
        directory / "db",
    ):
        private_directory(folder)

    manifest_bytes = read_checked_file(
        directory / "snapshot.json",
        1024 * 1024,
        private=True,
    )

    manifest = json.loads(manifest_bytes)

    if (
        manifest["schema_version"] != 1
        or manifest["scanner"] != "trivy"
        or manifest["database_version"] != 2
        or set(manifest["artifacts"]) != {
            "db/trivy.db",
            "db/metadata.json",
        }
    ):
        raise TrivyExecutionError("Invalid database snapshot.")

    metadata_bytes = read_checked_file(
        directory / "db/metadata.json",
        65536,
        private=True,
    )

    metadata_entry = manifest["artifacts"]["db/metadata.json"]

    if (
        len(metadata_bytes) != metadata_entry["size_bytes"]
        or sha256(metadata_bytes) != metadata_entry["sha256"]
    ):
        raise TrivyExecutionError("Database metadata changed.")

    metadata = json.loads(metadata_bytes)

    if (
        metadata["Version"] != 2
        or metadata["UpdatedAt"] != manifest["updated_at"]
        or metadata["NextUpdate"] != manifest["next_update"]
        or metadata["DownloadedAt"] != manifest["downloaded_at"]
    ):
        raise TrivyExecutionError("Database metadata mismatch.")

    updated = datetime.fromisoformat(metadata["UpdatedAt"])
    next_update = datetime.fromisoformat(metadata["NextUpdate"])

    now = datetime.now(timezone.utc)
    age = (now - updated).total_seconds() / 3600

    if (
        not -0.1 <= age <= MAX_DB_AGE_HOURS
        or next_update <= updated
    ):
        raise TrivyExecutionError("Database freshness violation.")

    database_hash = verify_database_file(
        directory / "db/trivy.db",
        manifest["artifacts"]["db/trivy.db"],
    )

    return DatabaseSnapshot(
        id=snapshot_id,
        directory=directory,
        database_sha256=database_hash,
        metadata_sha256=sha256(metadata_bytes),
        manifest_sha256=sha256(manifest_bytes),
        updated_at=updated,
        next_update=next_update,
    )


def optional_list(value):
    if value is None:
        return []

    if not isinstance(value, list):
        raise TrivyExecutionError("Invalid dependency collection.")

    return value


def required_string(value):
    if not isinstance(value, str) or not value.strip():
        raise TrivyExecutionError("Invalid dependency evidence.")

    return value


def validate_trivy_report(report_file, source):
    raw = read_checked_file(
        report_file, MAX_REPORT_BYTES, private=True
    )

    try:
        data = json.loads(raw.decode("utf-8"))

        if (
            data.get("SchemaVersion") != 2
            or data.get("ArtifactType") != "filesystem"
        ):
            raise TrivyExecutionError("Unexpected Trivy schema.")

        results = optional_list(data.get("Results"))

        source = source.resolve(strict=True)

        targets = set()
        findings = []
        package_count = 0

        for result in results:
            target = normalize_source_file(
                result["Target"], source
            )

            ecosystem = required_string(result["Type"])

            targets.add(target)

            packages = optional_list(
                result.get("Packages")
            )

            package_count += len(packages)

            vulnerabilities = optional_list(
                result.get("Vulnerabilities")
            )

            for item in vulnerabilities:
                fixed = item.get("FixedVersion")

                if fixed is not None and not isinstance(fixed, str):
                    raise TrivyExecutionError("Invalid fixed version.")

                findings.append(
                    DependencyFinding(
                        target=target,
                        ecosystem=ecosystem,
                        advisory=required_string(
                            item["VulnerabilityID"]
                        ),
                        package=required_string(
                            item["PkgName"]
                        ),
                        installed_version=required_string(
                            item["InstalledVersion"]
                        ),
                        fixed_version=fixed or None,
                        severity=required_string(
                            item["Severity"]
                        ),
                    )
                )

        return TrivyReport(
            target_count=len(targets),
            package_count=package_count,
            vulnerability_count=len(findings),
            report_sha256=sha256(raw),
            findings=tuple(findings),
        )

    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise TrivyExecutionError(
            "Invalid Trivy report."
        ) from error


def trivy_command(runtime, database, source, output):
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
        "--ro-bind", str(runtime.executable), "/trivy",
        "--ro-bind", str(source), "/source",
        "--tmpfs", "/cache",
        "--dir", "/cache/db",
        "--ro-bind", str(database.directory / "db"), "/cache/db",
        "--bind", str(output), "/output",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        "--dir", "/home",
        "--dir", "/home/scanner",
        "--chdir", "/source",
        "--clearenv",
        "--setenv", "HOME", "/home/scanner",
        "--setenv", "TMPDIR", "/tmp",
        "--setenv", "PATH", "/",
        "--",
        "/trivy",
        "fs",
        "--config", "",
        "--cache-dir", "/cache",
        "--cache-backend", "memory",
        "--skip-db-update",
        "--skip-java-db-update",
        "--skip-version-check",
        "--skip-vex-repo-update",
        "--offline-scan",
        "--scanners", "vuln",
        "--ignorefile", "",
        "--list-all-pkgs",
        "--parallel", "1",
        "--timeout", "90s",
        "--format", "json",
        "--output", "/output/trivy-results.json",
        "/source",
    ]


def run_trivy(
    session_factory,
    claim,
    prepared,
    *,
    database_snapshot_id,
):
    source = prepared.source

    workspace = (
        storage.DATA_ROOT
        / "assessment-workspaces"
        / claim.job_id
    )

    if (
        source.job_id != claim.job_id
        or source.snapshot_id != claim.snapshot_id
        or prepared.lease.job_id != claim.job_id
        or source.workspace != workspace
        or source.source_directory != workspace / "source"
    ):
        raise TrivyExecutionError("Prepared source mismatch.")

    private_directory(workspace)
    private_directory(source.source_directory)

    def heartbeat():
        with session_factory() as db:
            renew_worker_lease(db, claim)

    heartbeat()

    runtime = verify_trivy_runtime()

    database = verify_trivy_database(
        database_snapshot_id
    )

    heartbeat()

    results = workspace / "results"
    results.mkdir(mode=0o700, exist_ok=True)

    private_directory(results)

    output = results / "trivy"
    output.mkdir(mode=0o700)

    report_file = output / "trivy-results.json"
    console = workspace / "trivy-console.log"

    started = time.monotonic()

    exit_code = run_monitored_process(
        trivy_command(
            runtime,
            database,
            source.source_directory,
            output,
        ),
        working_directory=workspace,
        log_file=console,
        heartbeat=heartbeat,
        timeout_seconds=120,
        heartbeat_seconds=5,
    )

    if exit_code != 0:
        raise TrivyExecutionError("Trivy execution failed.")

    if verify_trivy_runtime() != runtime:
        raise TrivyExecutionError("Scanner runtime changed.")

    if verify_trivy_database(database_snapshot_id) != database:
        raise TrivyExecutionError("Database snapshot changed.")

    heartbeat()

    report = validate_trivy_report(
        report_file,
        source.source_directory,
    )

    return TrivyResult(
        scanner="trivy",
        status=(
            "partial"
            if report.target_count == 0
            or report.package_count == 0
            else "completed"
        ),
        exit_code=exit_code,
        snapshot_id=source.snapshot_id,
        git_commit=source.git_commit,
        database_snapshot_id=database.id,
        database_sha256=database.database_sha256,
        database_manifest_sha256=database.manifest_sha256,
        database_refresh_due=(
            datetime.now(timezone.utc) >= database.next_update
        ),
        report_file=report_file,
        console_file=console,
        duration_ms=int(
            (time.monotonic() - started) * 1000
        ),
        report=report,
    )
