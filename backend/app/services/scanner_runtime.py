import hashlib
import json
import os
import platform
import re
import stat

from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parents[3]

AUDIT = ROOT / "engagements" / "framework-audit"

SANDBOX_BASELINE = (
    AUDIT / "worker-sandbox-linux-arm64.json"
)

TOOLCHAIN_BASELINE = (
    AUDIT / "toolchain-linux-arm64-source.json"
)


class ScannerRuntimeError(Exception):
    """Scanner execution prerequisites are invalid."""


@dataclass(frozen=True, slots=True)
class NoirRuntime:
    noir: Path
    bwrap: Path
    prlimit: Path
    noir_version: str
    noir_sha256: str
    bwrap_sha256: str
    prlimit_sha256: str


def read_bounded_json(
    filename,
    maximum_bytes,
    private=False,
):
    descriptor = os.open(
        filename,
        os.O_RDONLY
        | os.O_NOFOLLOW
        | os.O_NONBLOCK,
    )

    with os.fdopen(descriptor, "rb") as file:
        info = os.fstat(file.fileno())

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_nlink != 1
            or info.st_mode & 0o022
            or (private and info.st_mode & 0o077)
            or info.st_size > maximum_bytes
        ):
            raise ScannerRuntimeError(
                "Unexpected scanner JSON file."
            )

        content = file.read(maximum_bytes + 1)

    if len(content) > maximum_bytes:
        raise ScannerRuntimeError(
            "Scanner JSON size limit exceeded."
        )

    return json.loads(content)


def executable_digest(executable, expected):
    if (
        not isinstance(expected, str)
        or not re.fullmatch(
            r"[a-f0-9]{64}",
            expected,
        )
    ):
        raise ScannerRuntimeError(
            "Invalid executable checksum baseline."
        )

    executable = executable.resolve(strict=True)

    info = executable.stat()

    if (
        not stat.S_ISREG(info.st_mode)
        or info.st_mode & 0o022
        or not os.access(executable, os.X_OK)
    ):
        raise ScannerRuntimeError(
            "Invalid scanner executable."
        )

    digest = hashlib.sha256()

    with executable.open("rb") as file:
        for chunk in iter(
            lambda: file.read(1024 * 1024),
            b"",
        ):
            digest.update(chunk)

    actual = digest.hexdigest()

    if actual != expected:
        raise ScannerRuntimeError(
            f"Executable checksum mismatch: {executable.name}"
        )

    return executable, actual


def verify_noir_runtime():
    try:
        if (
            platform.system() != "Linux"
            or platform.machine() not in (
                "aarch64",
                "arm64",
            )
        ):
            raise ScannerRuntimeError(
                "Unsupported scanner execution platform."
            )

        sandbox = read_bounded_json(
            SANDBOX_BASELINE,
            1024 * 1024,
        )

        toolchain = read_bounded_json(
            TOOLCHAIN_BASELINE,
            1024 * 1024,
        )

        for baseline in (sandbox, toolchain):
            if (
                baseline.get("schema_version") != 1
                or baseline.get("platform") != platform.system()
                or baseline.get("architecture")
                != platform.machine()
            ):
                raise ScannerRuntimeError(
                    "Scanner baseline platform mismatch."
                )

        if toolchain.get("profile") != "linux-arm64-source":
            raise ScannerRuntimeError(
                "Invalid source toolchain profile."
            )

        noir_info = toolchain["tools"]["noir"]

        noir, noir_hash = executable_digest(
            Path.home() / ".local/bin/noir",
            noir_info["executable_sha256"],
        )

        bwrap, bwrap_hash = executable_digest(
            Path("/usr/bin/bwrap"),
            sandbox["tools"]["bwrap"]["executable_sha256"],
        )

        prlimit, prlimit_hash = executable_digest(
            Path("/usr/bin/prlimit"),
            sandbox["tools"]["prlimit"]["executable_sha256"],
        )

        return NoirRuntime(
            noir=noir,
            bwrap=bwrap,
            prlimit=prlimit,
            noir_version=noir_info["version"],
            noir_sha256=noir_hash,
            bwrap_sha256=bwrap_hash,
            prlimit_sha256=prlimit_hash,
        )

    except (
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ) as error:
        raise ScannerRuntimeError(
            "Scanner runtime verification failed."
        ) from error
