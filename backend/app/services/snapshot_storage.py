import hashlib
import json
import os
import re
import stat

from pathlib import Path
from uuid import UUID, uuid4

from app.services.source_snapshot import (
    build_source_snapshot,
    SnapshotError,
    MAX_ARCHIVE_BYTES,
    MAX_FILES,
)


DATA_ROOT = Path(__file__).resolve().parents[2] / "data"

STORE = DATA_ROOT / "source-snapshots"
INTAKE = DATA_ROOT / "source-intake"


def require_private_directory(directory):
    directory.mkdir(
        mode=0o700,
        parents=True,
        exist_ok=True,
    )

    info = directory.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
        or directory.resolve() != directory
    ):
        raise SnapshotError(
            "Snapshot storage must be private."
        )


def open_private_file(path, maximum_bytes):
    fd = os.open(
        path,
        os.O_RDONLY | os.O_NOFOLLOW | os.O_CLOEXEC,
    )

    try:
        info = os.fstat(fd)

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or not 0 < info.st_size <= maximum_bytes
        ):
            raise SnapshotError(
                "Invalid private snapshot artifact."
            )

        return os.fdopen(fd, "rb")

    except BaseException:
        os.close(fd)
        raise


def stage_snapshot(engagement_id):
    engagement_id = str(UUID(str(engagement_id)))

    repository = INTAKE / engagement_id / "repository"

    if not repository.is_dir():
        raise SnapshotError(
            "Authorized local intake repository is missing."
        )

    if repository.resolve() != repository:
        raise SnapshotError(
            "Symbolic intake paths are not supported."
        )

    require_private_directory(STORE)

    snapshot_id = str(uuid4())

    archive = STORE / f"{snapshot_id}.tar"
    manifest = STORE / f"{snapshot_id}.json"

    metadata = build_source_snapshot(
        repository,
        archive,
    )

    metadata.update({
        "snapshot_id": snapshot_id,
        "engagement_id": engagement_id,
    })

    created_manifest = False

    try:
        fd = os.open(
            manifest,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600,
        )

        created_manifest = True

        with os.fdopen(fd, "w", encoding="utf-8") as file:
            json.dump(metadata, file, indent=2)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())

    except BaseException:
        archive.unlink(missing_ok=True)

        if created_manifest:
            manifest.unlink(missing_ok=True)

        raise

    return metadata


def verify_staged_snapshot(snapshot_id):
    snapshot_id = str(UUID(str(snapshot_id)))

    require_private_directory(STORE)

    manifest = STORE / f"{snapshot_id}.json"

    with open_private_file(manifest, 4096) as file:
        metadata = json.load(file)

    required = {
        "snapshot_id",
        "engagement_id",
        "git_commit",
        "archive_sha256",
        "archive_size_bytes",
        "file_count",
    }

    if (
        not isinstance(metadata, dict)
        or set(metadata) != required
        or metadata["snapshot_id"] != snapshot_id
    ):
        raise SnapshotError("Invalid snapshot manifest.")

    if not isinstance(metadata["engagement_id"], str):
        raise SnapshotError("Invalid engagement identifier.")

    UUID(metadata["engagement_id"])

    if not re.fullmatch(
        r"[a-f0-9]{40}|[a-f0-9]{64}",
        metadata["git_commit"],
    ):
        raise SnapshotError("Invalid source commit.")

    if not re.fullmatch(
        r"[a-f0-9]{64}",
        metadata["archive_sha256"],
    ):
        raise SnapshotError("Invalid archive fingerprint.")

    size = metadata["archive_size_bytes"]
    count = metadata["file_count"]

    if (
        type(size) is not int
        or not 0 < size <= MAX_ARCHIVE_BYTES
        or type(count) is not int
        or not 0 < count <= MAX_FILES
    ):
        raise SnapshotError("Invalid snapshot limits.")

    archive = STORE / f"{snapshot_id}.tar"

    with open_private_file(
        archive,
        MAX_ARCHIVE_BYTES,
    ) as file:

        before = os.fstat(file.fileno())

        digest = hashlib.file_digest(
            file,
            "sha256",
        ).hexdigest()

        after = os.fstat(file.fileno())

        if (
            before.st_size != size
            or after.st_size != size
            or before.st_mtime_ns != after.st_mtime_ns
            or digest != metadata["archive_sha256"]
        ):
            raise SnapshotError(
                "Source archive integrity verification failed."
            )

    return metadata
