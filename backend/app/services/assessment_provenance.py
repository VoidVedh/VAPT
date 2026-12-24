import hashlib
import re

from app.services.scanner_runtime import (
    ROOT,
    TOOLCHAIN_BASELINE,
    SANDBOX_BASELINE,
)

from app.services.gitleaks_adapter import RUNTIME_BASELINE

from app.services.trivy_adapter import DB_ROOT

from app.services.opengrep_adapter import (
    read_checked_file,
    write_private_file,
    private_directory,
)


class ProvenanceError(Exception):
    pass


def configuration_sources(database_snapshot_id):
    if not re.fullmatch(
        r"db-[A-Za-z0-9_-]{1,64}",
        database_snapshot_id,
    ):
        raise ProvenanceError("Invalid database snapshot ID.")

    return {
        "toolchain-baseline.json": (
            TOOLCHAIN_BASELINE, True
        ),
        "sandbox-baseline.json": (
            SANDBOX_BASELINE, True
        ),
        "gitleaks-runtime.json": (
            RUNTIME_BASELINE, True
        ),
        "sast-ruleset.json": (
            ROOT / "05-config/sast-ruleset.json", False
        ),
        "trivy-db-snapshot.json": (
            DB_ROOT / database_snapshot_id / "snapshot.json",
            True,
        ),
    }


def capture_provenance(workspace, database_snapshot_id):
    directory = workspace / "provenance"

    directory.mkdir(mode=0o700)

    private_directory(directory)

    captured = {}

    for name, (filename, private) in (
        configuration_sources(database_snapshot_id).items()
    ):
        content = read_checked_file(
            filename,
            1024 * 1024,
            private=private,
        )

        write_private_file(
            directory / name,
            content,
        )

        captured[name] = hashlib.sha256(
            content
        ).hexdigest()

    return captured


def verify_provenance(
    workspace,
    database_snapshot_id,
    captured,
):
    sources = configuration_sources(database_snapshot_id)

    if set(sources) != set(captured):
        raise ProvenanceError("Configuration inventory changed.")

    for name, (filename, private) in sources.items():
        original = read_checked_file(
            filename,
            1024 * 1024,
            private=private,
        )

        stored = read_checked_file(
            workspace / "provenance" / name,
            1024 * 1024,
            private=True,
        )

        if (
            hashlib.sha256(original).hexdigest()
            != captured[name]
            or hashlib.sha256(stored).hexdigest()
            != captured[name]
        ):
            raise ProvenanceError(
                "Assessment configuration changed."
            )
