import hashlib
import json
import os
import platform
import stat
import time

from dataclasses import dataclass
from pathlib import Path

from app.services import snapshot_storage as storage

from app.services.scanner_runtime import (
    ROOT,
    TOOLCHAIN_BASELINE,
    SANDBOX_BASELINE,
    executable_digest,
    read_bounded_json,
)

from app.services.scanner_process import run_monitored_process

from app.services.worker_lease import renew_worker_lease


MAX_REPORT_BYTES = 16 * 1024 * 1024
MAX_RULESET_BYTES = 32 * 1024 * 1024
TIMEOUT_SECONDS = 90


class OpengrepExecutionError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class OpengrepRuntime:
    executable: Path
    bwrap: Path
    prlimit: Path
    version: str
    executable_sha256: str
    bwrap_sha256: str
    prlimit_sha256: str
    ruleset: Path
    ruleset_sha256: str


@dataclass(frozen=True, slots=True)
class FindingLocation:
    rule: str
    file: str
    start_line: int
    end_line: int
    severity: str


@dataclass(frozen=True, slots=True)
class OpengrepReport:
    finding_count: int
    analysis_error_count: int
    scanned_file_count: int
    skipped_rule_count: int | None
    skipped_path_count: int | None
    report_sha256: str
    locations: tuple[FindingLocation, ...]


@dataclass(frozen=True, slots=True)
class OpengrepResult:
    scanner: str
    status: str
    exit_code: int
    snapshot_id: str
    git_commit: str
    ruleset_sha256: str
    report_file: Path
    console_file: Path
    duration_ms: int
    unreported_file_count: int
    report: OpengrepReport


def read_checked_file(filename, limit, *, private):
    fd = os.open(
        filename,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
    )

    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or info.st_mode & 0o022
            or (private and info.st_mode & 0o077)
            or info.st_size > limit
        ):
            raise OpengrepExecutionError(
                "Invalid scanner input or evidence file."
            )

        content = stream.read(limit + 1)

    if len(content) > limit:
        raise OpengrepExecutionError("File exceeds size limit.")

    return content


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def verify_opengrep_runtime():
    if (
        platform.system() != "Linux"
        or platform.machine() not in ("aarch64", "arm64")
    ):
        raise OpengrepExecutionError("Unsupported worker platform.")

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
            raise OpengrepExecutionError("Runtime baseline mismatch.")

    if toolchain.get("profile") != "linux-arm64-source":
        raise OpengrepExecutionError("Unsupported toolchain profile.")

    tools = toolchain["tools"]
    sandbox_tools = sandbox["tools"]

    executable, executable_hash = executable_digest(
        Path.home() / ".local/bin/opengrep",
        tools["opengrep"]["executable_sha256"],
    )

    bwrap, bwrap_hash = executable_digest(
        Path("/usr/bin/bwrap"),
        sandbox_tools["bwrap"]["executable_sha256"],
    )

    prlimit, prlimit_hash = executable_digest(
        Path("/usr/bin/prlimit"),
        sandbox_tools["prlimit"]["executable_sha256"],
    )

    metadata = read_bounded_json(
        ROOT / "05-config/sast-ruleset.json",
        1024 * 1024,
        private=False,
    )

    version = tools["opengrep"]["version"]

    if (
        metadata.get("schema_version") != 1
        or metadata.get("scanner") != "opengrep"
        or metadata.get("scanner_version") != version
    ):
        raise OpengrepExecutionError("Ruleset metadata mismatch.")

    ruleset = (
        ROOT / "engagements/framework-audit/rulesets"
        / "security-audit.yml"
    )

    digest = sha256(
        read_checked_file(
            ruleset, MAX_RULESET_BYTES, private=False
        )
    )

    if digest != metadata.get("sha256"):
        raise OpengrepExecutionError("Ruleset checksum mismatch.")

    return OpengrepRuntime(
        executable,
        bwrap,
        prlimit,
        version,
        executable_hash,
        bwrap_hash,
        prlimit_hash,
        ruleset,
        digest,
    )


def normalize_source_file(value, source):
    if (
        not isinstance(value, str)
        or not value
        or len(value) > 4096
        or "\\" in value
        or any(ord(char) < 32 for char in value)
    ):
        raise OpengrepExecutionError("Invalid finding path.")

    if value.startswith("/source/"):
        value = value[len("/source/"):]

    parts = value.split("/")

    if any(part in ("", ".", "..") for part in parts):
        raise OpengrepExecutionError("Unsafe finding path.")

    candidate = source.joinpath(*parts)

    if (
        not candidate.is_file()
        or candidate.resolve(strict=True) != candidate
        or not candidate.is_relative_to(source)
    ):
        raise OpengrepExecutionError("Unknown source file.")

    return "/".join(parts)


def optional_count(value):
    if value is None:
        return None

    if not isinstance(value, list):
        raise OpengrepExecutionError("Invalid coverage entries.")

    return len(value)


def validate_opengrep_report(report_file, source):
    raw = read_checked_file(
        report_file, MAX_REPORT_BYTES, private=True
    )

    source = source.resolve(strict=True)

    try:
        data = json.loads(raw.decode("utf-8"))

        findings = data["results"]
        errors = data["errors"]
        coverage = data["paths"]
        scanned = coverage["scanned"]

        if not all(
            isinstance(value, list)
            for value in (findings, errors, scanned)
        ):
            raise ValueError("Unexpected report schema.")

        scanned_files = {
            normalize_source_file(value, source)
            for value in scanned
        }

        locations = []

        for finding in findings:
            filename = normalize_source_file(
                finding["path"], source
            )

            start = finding["start"]["line"]
            end = finding["end"]["line"]
            rule = finding["check_id"]
            severity = finding["extra"]["severity"]

            if (
                filename not in scanned_files
                or type(start) is not int
                or type(end) is not int
                or start < 1
                or end < start
                or not isinstance(rule, str)
                or not rule
                or not isinstance(severity, str)
                or not severity
            ):
                raise ValueError("Invalid finding location.")

            locations.append(
                FindingLocation(
                    rule,
                    filename,
                    start,
                    end,
                    severity,
                )
            )

        return OpengrepReport(
            finding_count=len(findings),
            analysis_error_count=len(errors),
            scanned_file_count=len(scanned_files),
            skipped_rule_count=optional_count(
                data.get("skipped_rules")
            ),
            skipped_path_count=optional_count(
                coverage.get("skipped")
            ),
            report_sha256=sha256(raw),
            locations=tuple(locations),
        )

    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise OpengrepExecutionError(
            "Invalid Opengrep report."
        ) from error


def private_directory(directory):
    info = directory.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise OpengrepExecutionError("Unsafe assessment directory.")


def write_private_file(filename, content):
    fd = os.open(
        filename,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
        0o600,
    )

    with os.fdopen(fd, "wb") as stream:
        stream.write(content)


def opengrep_command(runtime, source, output, rules, ignore):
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
        "--ro-bind", str(runtime.executable), "/opengrep",
        "--ro-bind", str(source), "/source",
        "--dir", "/rules",
        "--ro-bind", str(rules), "/rules/security-audit.yml",
        "--ro-bind", str(ignore), "/rules/approved-ignore",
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
        "--setenv", "NO_COLOR", "1",
        "--",
        "/opengrep",
        "scan",
        "--config", "/rules/security-audit.yml",
        "--project-root=/source",
        "--semgrepignore-filename=/rules/approved-ignore",
        "--timeout=5",
        "--max-memory=512",
        "--strict",
        "--json",
        "-o", "/output/opengrep-results.json",
        "/source",
    ]


def run_opengrep(session_factory, claim, prepared):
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
        raise OpengrepExecutionError("Prepared source mismatch.")

    private_directory(workspace)
    private_directory(source.source_directory)

    runtime = verify_opengrep_runtime()

    inputs = workspace / "opengrep-inputs"
    inputs.mkdir(mode=0o700)

    rules = inputs / "security-audit.yml"
    ignore = inputs / "approved-ignore"

    rules_bytes = read_checked_file(
        runtime.ruleset,
        MAX_RULESET_BYTES,
        private=False,
    )

    if sha256(rules_bytes) != runtime.ruleset_sha256:
        raise OpengrepExecutionError("Ruleset changed.")

    write_private_file(rules, rules_bytes)

    ignore_bytes = b"# Centrally controlled assessment exclusions\n"
    write_private_file(ignore, ignore_bytes)

    results = workspace / "results"
    results.mkdir(mode=0o700, exist_ok=True)
    private_directory(results)

    output = results / "opengrep"
    output.mkdir(mode=0o700)

    report_file = output / "opengrep-results.json"
    console = workspace / "opengrep-console.log"

    def heartbeat():
        with session_factory() as db:
            renew_worker_lease(db, claim)

    started = time.monotonic()

    exit_code = run_monitored_process(
        opengrep_command(
            runtime,
            source.source_directory,
            output,
            rules,
            ignore,
        ),
        working_directory=workspace,
        log_file=console,
        heartbeat=heartbeat,
        timeout_seconds=TIMEOUT_SECONDS,
        heartbeat_seconds=5,
    )

    if exit_code != 0:
        raise OpengrepExecutionError(
            "Opengrep execution did not complete successfully."
        )

    if verify_opengrep_runtime() != runtime:
        raise OpengrepExecutionError("Scanner runtime changed.")

    if sha256(
        read_checked_file(
            rules, MAX_RULESET_BYTES, private=True
        )
    ) != runtime.ruleset_sha256:
        raise OpengrepExecutionError("Ruleset evidence changed.")

    if read_checked_file(
        ignore, 4096, private=True
    ) != ignore_bytes:
        raise OpengrepExecutionError("Exclusion policy changed.")

    report = validate_opengrep_report(
        report_file,
        source.source_directory,
    )

    partial = (
        report.analysis_error_count > 0
        or report.scanned_file_count == 0
        or bool(report.skipped_rule_count)
        or bool(report.skipped_path_count)
    )

    return OpengrepResult(
        scanner="opengrep",
        status="partial" if partial else "completed",
        exit_code=exit_code,
        snapshot_id=source.snapshot_id,
        git_commit=source.git_commit,
        ruleset_sha256=runtime.ruleset_sha256,
        report_file=report_file,
        console_file=console,
        duration_ms=int(
            (time.monotonic() - started) * 1000
        ),
        unreported_file_count=max(
            0, source.file_count - report.scanned_file_count
        ),
        report=report,
    )
