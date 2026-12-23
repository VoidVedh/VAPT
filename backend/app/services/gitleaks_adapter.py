import hashlib
import json
import os
import platform
import re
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

from app.services.opengrep_adapter import (
    read_checked_file,
    normalize_source_file,
    private_directory,
    write_private_file,
)

from app.services.scanner_process import run_monitored_process
from app.services.worker_lease import renew_worker_lease


RUNTIME_BASELINE = (
    ROOT / "engagements/framework-audit"
    / "gitleaks-runtime-linux-arm64.json"
)

POLICY = ROOT / "05-config/gitleaks-policy.toml"

MAX_REPORT_BYTES = 16 * 1024 * 1024


class GitleaksExecutionError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class GitleaksRuntime:
    executable: Path
    bwrap: Path
    prlimit: Path
    loader: Path
    libc: Path
    package_version: str
    executable_sha256: str
    bwrap_sha256: str
    prlimit_sha256: str
    loader_sha256: str
    libc_sha256: str
    policy_sha256: str


@dataclass(frozen=True, slots=True)
class SecretFinding:
    rule: str
    file: str
    start_line: int
    end_line: int


@dataclass(frozen=True, slots=True)
class GitleaksReport:
    finding_count: int
    report_sha256: str
    findings: tuple[SecretFinding, ...]


@dataclass(frozen=True, slots=True)
class GitleaksResult:
    scanner: str
    status: str
    exit_code: int
    snapshot_id: str
    git_commit: str
    policy_sha256: str
    report_file: Path
    console_file: Path
    duration_ms: int
    report: GitleaksReport


def sha256(content):
    return hashlib.sha256(content).hexdigest()


def verify_library(filename, expected):
    if (
        not isinstance(expected, str)
        or not re.fullmatch(r"[a-f0-9]{64}", expected)
    ):
        raise GitleaksExecutionError("Invalid library checksum.")

    resolved = Path(filename).resolve(strict=True)

    fd = os.open(
        resolved,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK,
    )

    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(stream.fileno())

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != 0
            or info.st_mode & 0o022
        ):
            raise GitleaksExecutionError(
                "Unsafe runtime library."
            )

        digest = hashlib.file_digest(
            stream, "sha256"
        ).hexdigest()

    if digest != expected:
        raise GitleaksExecutionError(
            "Runtime library checksum mismatch."
        )

    return resolved, digest


def verify_gitleaks_runtime():
    if (
        platform.system() != "Linux"
        or platform.machine() not in ("aarch64", "arm64")
    ):
        raise GitleaksExecutionError("Unsupported platform.")

    toolchain = read_bounded_json(
        TOOLCHAIN_BASELINE, 1024 * 1024, private=True
    )

    sandbox = read_bounded_json(
        SANDBOX_BASELINE, 1024 * 1024, private=True
    )

    baseline = read_bounded_json(
        RUNTIME_BASELINE, 1024 * 1024, private=True
    )

    for item in (toolchain, sandbox, baseline):
        if (
            item.get("schema_version") != 1
            or item.get("platform") != platform.system()
            or item.get("architecture") != platform.machine()
        ):
            raise GitleaksExecutionError(
                "Runtime baseline mismatch."
            )

    if (
        toolchain.get("profile") != "linux-arm64-source"
        or baseline.get("scanner") != "gitleaks"
    ):
        raise GitleaksExecutionError("Invalid worker profile.")

    executable, executable_hash = executable_digest(
        Path("/usr/bin/gitleaks"),
        toolchain["tools"]["gitleaks"]["executable_sha256"],
    )

    bwrap, bwrap_hash = executable_digest(
        Path("/usr/bin/bwrap"),
        sandbox["tools"]["bwrap"]["executable_sha256"],
    )

    prlimit, prlimit_hash = executable_digest(
        Path("/usr/bin/prlimit"),
        sandbox["tools"]["prlimit"]["executable_sha256"],
    )

    loader, loader_hash = verify_library(
        "/lib/ld-linux-aarch64.so.1",
        baseline["libraries"]["loader"]["sha256"],
    )

    libc, libc_hash = verify_library(
        "/lib/aarch64-linux-gnu/libc.so.6",
        baseline["libraries"]["libc"]["sha256"],
    )

    policy_hash = sha256(
        read_checked_file(
            POLICY, 65536, private=False
        )
    )

    if policy_hash != baseline["policy_sha256"]:
        raise GitleaksExecutionError("Policy checksum mismatch.")

    return GitleaksRuntime(
        executable,
        bwrap,
        prlimit,
        loader,
        libc,
        baseline["package_version"],
        executable_hash,
        bwrap_hash,
        prlimit_hash,
        loader_hash,
        libc_hash,
        policy_hash,
    )


def validate_gitleaks_report(report_file, source, exit_code):
    if exit_code not in (0, 10):
        raise GitleaksExecutionError("Unexpected scanner exit.")

    raw = read_checked_file(
        report_file, MAX_REPORT_BYTES, private=True
    )

    try:
        data = json.loads(raw.decode("utf-8"))

        if data is None and exit_code == 0:
            data = []

        if not isinstance(data, list):
            raise GitleaksExecutionError("Invalid report schema.")

        if bool(data) != (exit_code == 10):
            raise GitleaksExecutionError(
                "Findings and scanner exit code disagree."
            )

        source = source.resolve(strict=True)

        findings = []

        for item in data:
            if (
                item.get("Secret") != "REDACTED"
                or not isinstance(item.get("Match"), str)
                or "REDACTED" not in item["Match"]
            ):
                raise GitleaksExecutionError(
                    "Expected redaction is missing."
                )

            rule = item["RuleID"]

            filename = normalize_source_file(
                item["File"], source
            )

            start = item["StartLine"]
            end = item["EndLine"]

            if (
                not isinstance(rule, str)
                or not re.fullmatch(
                    r"[A-Za-z0-9_.-]{1,200}", rule
                )
                or type(start) is not int
                or type(end) is not int
                or start < 1
                or end < start
            ):
                raise GitleaksExecutionError(
                    "Invalid secret finding metadata."
                )

            findings.append(
                SecretFinding(
                    rule=rule,
                    file=filename,
                    start_line=start,
                    end_line=end,
                )
            )

        return GitleaksReport(
            finding_count=len(findings),
            report_sha256=sha256(raw),
            findings=tuple(findings),
        )

    except (ValueError, TypeError, KeyError, AttributeError) as error:
        raise GitleaksExecutionError(
            "Invalid Gitleaks report."
        ) from error


def gitleaks_command(runtime, source, output, policy, ignore):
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
        "--ro-bind", str(runtime.executable), "/gitleaks",
        "--dir", "/lib",
        "--dir", "/lib/aarch64-linux-gnu",
        "--ro-bind", str(runtime.loader), "/lib/ld-linux-aarch64.so.1",
        "--ro-bind", str(runtime.libc), "/lib/aarch64-linux-gnu/libc.so.6",
        "--ro-bind", str(source), "/source",
        "--dir", "/rules",
        "--ro-bind", str(policy), "/rules/gitleaks-policy.toml",
        "--ro-bind", str(ignore), "/rules/approved-ignore",
        "--bind", str(output), "/output",
        "--proc", "/proc",
        "--dev", "/dev",
        "--tmpfs", "/tmp",
        "--dir", "/home",
        "--dir", "/home/scanner",
        "--chdir", "/tmp",
        "--clearenv",
        "--setenv", "HOME", "/home/scanner",
        "--setenv", "TMPDIR", "/tmp",
        "--setenv", "PATH", "/",
        "--setenv", "LD_LIBRARY_PATH", "/lib/aarch64-linux-gnu",
        "--",
        "/gitleaks",
        "dir",
        "/source",
        "--config", "/rules/gitleaks-policy.toml",
        "--gitleaks-ignore-path", "/rules/approved-ignore",
        "--ignore-gitleaks-allow",
        "--redact=100",
        "--exit-code", "10",
        "--report-format", "json",
        "--report-path", "/output/gitleaks-results.json",
        "--no-banner",
        "--no-color",
    ]


def run_gitleaks(session_factory, claim, prepared):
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
        raise GitleaksExecutionError(
            "Prepared source mismatch."
        )

    private_directory(workspace)
    private_directory(source.source_directory)

    runtime = verify_gitleaks_runtime()

    inputs = workspace / "gitleaks-inputs"
    inputs.mkdir(mode=0o700)

    policy = inputs / "gitleaks-policy.toml"
    ignore = inputs / "approved-ignore"

    policy_bytes = read_checked_file(
        POLICY, 65536, private=False
    )

    if sha256(policy_bytes) != runtime.policy_sha256:
        raise GitleaksExecutionError("Policy changed.")

    write_private_file(policy, policy_bytes)
    write_private_file(ignore, b"")

    results = workspace / "results"
    results.mkdir(mode=0o700, exist_ok=True)

    private_directory(results)

    output = results / "gitleaks"
    output.mkdir(mode=0o700)

    report_file = output / "gitleaks-results.json"
    console = workspace / "gitleaks-console.log"

    def heartbeat():
        with session_factory() as db:
            renew_worker_lease(db, claim)

    started = time.monotonic()

    exit_code = run_monitored_process(
        gitleaks_command(
            runtime,
            source.source_directory,
            output,
            policy,
            ignore,
        ),
        working_directory=workspace,
        log_file=console,
        heartbeat=heartbeat,
        timeout_seconds=90,
        heartbeat_seconds=5,
    )

    if exit_code not in (0, 10):
        raise GitleaksExecutionError(
            "Gitleaks execution failed."
        )

    if verify_gitleaks_runtime() != runtime:
        raise GitleaksExecutionError("Runtime changed.")

    if (
        read_checked_file(
            policy, 65536, private=True
        ) != policy_bytes
        or read_checked_file(
            ignore, 4096, private=True
        ) != b""
    ):
        raise GitleaksExecutionError("Scanner policy changed.")

    heartbeat()

    report = validate_gitleaks_report(
        report_file,
        source.source_directory,
        exit_code,
    )

    return GitleaksResult(
        scanner="gitleaks",
        status="completed",
        exit_code=exit_code,
        snapshot_id=source.snapshot_id,
        git_commit=source.git_commit,
        policy_sha256=runtime.policy_sha256,
        report_file=report_file,
        console_file=console,
        duration_ms=int(
            (time.monotonic() - started) * 1000
        ),
        report=report,
    )
