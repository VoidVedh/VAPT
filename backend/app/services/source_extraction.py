import hashlib
import os
import re
import shutil
import stat
import tarfile

from dataclasses import dataclass
from pathlib import Path
from uuid import UUID

from app.services import snapshot_storage

from app.services.snapshot_binding import (
    SnapshotBindingError,
    verify_registered_snapshot,
)


MAX_ARCHIVE_BYTES = 128 * 1024 * 1024
MAX_TOTAL_BYTES = 100 * 1024 * 1024
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_FILES = 10000
CHUNK_BYTES = 64 * 1024


class SourceExtractionError(Exception):
    """Source archive could not be safely extracted."""


@dataclass(frozen=True, slots=True)
class ExtractedSource:
    job_id: str
    snapshot_id: str
    git_commit: str
    archive_sha256: str
    workspace: Path
    source_directory: Path
    file_count: int
    total_bytes: int


def private_directory(directory):
    info = directory.lstat()

    if (
        not stat.S_ISDIR(info.st_mode)
        or info.st_uid != os.getuid()
        or info.st_mode & 0o077
    ):
        raise SourceExtractionError(
            "Assessment directory is not private."
        )


def canonical_uuid(value):
    result = str(UUID(str(value)))

    if result != str(value):
        raise SourceExtractionError(
            "Invalid assessment identifier."
        )

    return result


def safe_member_parts(name):
    if (
        not isinstance(name, str)
        or not name
        or name.startswith("/")
        or "\\" in name
        or any(
            ord(character) < 32
            or ord(character) == 127
            for character in name
        )
        or len(name.encode("utf-8")) > 4096
    ):
        raise SourceExtractionError(
            "Invalid archive file path."
        )

    parts = name.split("/")

    if any(
        part in ("", ".", "..")
        or part.casefold() == ".git"
        or len(part.encode("utf-8")) > 255
        for part in parts
    ):
        raise SourceExtractionError(
            "Unsafe archive path component."
        )

    return parts


def copy_verified_archive(
    source,
    destination,
    expected_size,
    expected_sha256,
):
    descriptor = os.open(
        source,
        os.O_RDONLY
        | os.O_NOFOLLOW
        | os.O_NONBLOCK,
    )

    digest = hashlib.sha256()
    copied = 0

    with os.fdopen(descriptor, "rb") as archive:
        info = os.fstat(archive.fileno())

        if (
            not stat.S_ISREG(info.st_mode)
            or info.st_uid != os.getuid()
            or info.st_mode & 0o077
            or info.st_size != expected_size
        ):
            raise SourceExtractionError(
                "Invalid registered archive file."
            )

        while True:
            chunk = archive.read(CHUNK_BYTES)

            if not chunk:
                break

            copied += len(chunk)

            if (
                copied > expected_size
                or copied > MAX_ARCHIVE_BYTES
            ):
                raise SourceExtractionError(
                    "Archive size limit exceeded."
                )

            digest.update(chunk)
            destination.write(chunk)

    if (
        copied != expected_size
        or digest.hexdigest() != expected_sha256
    ):
        raise SourceExtractionError(
            "Archive copy integrity verification failed."
        )

    destination.flush()
    destination.seek(0)


def extract_regular_files(archive_copy, source_directory):
    seen = set()
    total_bytes = 0
    file_count = 0

    with tarfile.open(
        fileobj=archive_copy,
        mode="r:",
    ) as archive:

        for member in archive:
            file_count += 1

            if file_count > MAX_FILES:
                raise SourceExtractionError(
                    "Archive file count limit exceeded."
                )

            if (
                member.type
                not in (tarfile.REGTYPE, tarfile.AREGTYPE)
                or member.sparse
                or member.linkname
            ):
                raise SourceExtractionError(
                    "Only regular archive files are permitted."
                )

            parts = safe_member_parts(member.name)

            if member.name in seen:
                raise SourceExtractionError(
                    "Duplicate archive entry."
                )

            seen.add(member.name)

            if (
                type(member.size) is not int
                or member.size < 0
                or member.size > MAX_FILE_BYTES
            ):
                raise SourceExtractionError(
                    "Archive member size limit exceeded."
                )

            total_bytes += member.size

            if total_bytes > MAX_TOTAL_BYTES:
                raise SourceExtractionError(
                    "Extracted source size limit exceeded."
                )

            parent = source_directory

            for part in parts[:-1]:
                parent = parent / part

                parent.mkdir(
                    mode=0o700,
                    exist_ok=True,
                )

                private_directory(parent)

            target = parent / parts[-1]

            member_file = archive.extractfile(member)

            if member_file is None:
                raise SourceExtractionError(
                    "Archive member could not be opened."
                )

            with member_file:
                descriptor = os.open(
                    target,
                    os.O_WRONLY
                    | os.O_CREAT
                    | os.O_EXCL
                    | os.O_NOFOLLOW,
                    0o600,
                )

                with os.fdopen(
                    descriptor, "wb"
                ) as output:
                    remaining = member.size

                    while remaining:
                        chunk = member_file.read(
                            min(
                                CHUNK_BYTES,
                                remaining,
                            )
                        )

                        if not chunk:
                            raise SourceExtractionError(
                                "Incomplete archive member."
                            )

                        output.write(chunk)
                        remaining -= len(chunk)

    if not file_count:
        raise SourceExtractionError(
            "Source archive is empty."
        )

    return file_count, total_bytes


def extract_verified_snapshot(snapshot, job_id):
    """
    Extract a registered source snapshot.

    The snapshot must come from the trusted database.
    The job identifier must be assigned by the backend.

    This service does not execute application code or scanners.
    """

    workspace = None
    created = False

    try:
        job_id = canonical_uuid(job_id)

        snapshot_id = canonical_uuid(
            snapshot.id
        )

        canonical_uuid(
            snapshot.engagement_id
        )

        expected_size = snapshot.archive_size_bytes
        expected_digest = snapshot.archive_sha256

        if (
            type(expected_size) is not int
            or expected_size <= 0
            or expected_size > MAX_ARCHIVE_BYTES
            or not isinstance(expected_digest, str)
            or not re.fullmatch(
                r"[a-f0-9]{64}",
                expected_digest,
            )
        ):
            raise SourceExtractionError(
                "Invalid registered archive identity."
            )

        identity = verify_registered_snapshot(
            snapshot
        )

        private_directory(
            snapshot_storage.DATA_ROOT
        )

        private_directory(
            snapshot_storage.STORE
        )

        root = (
            snapshot_storage.DATA_ROOT
            / "assessment-workspaces"
        )

        root.mkdir(
            mode=0o700,
            exist_ok=True,
        )

        private_directory(root)

        workspace = root / job_id

        workspace.mkdir(
            mode=0o700,
            exist_ok=False,
        )

        created = True

        source_directory = workspace / "source"

        source_directory.mkdir(
            mode=0o700,
        )

        original_archive = (
            snapshot_storage.STORE
            / f"{snapshot_id}.tar"
        )

        copy_path = workspace / ".snapshot.tar"

        descriptor = os.open(
            copy_path,
            os.O_RDWR
            | os.O_CREAT
            | os.O_EXCL
            | os.O_NOFOLLOW,
            0o600,
        )

        with os.fdopen(
            descriptor,
            "w+b",
        ) as archive_copy:

            copy_verified_archive(
                original_archive,
                archive_copy,
                expected_size,
                expected_digest,
            )

            file_count, total_bytes = (
                extract_regular_files(
                    archive_copy,
                    source_directory,
                )
            )

        copy_path.unlink()

        return ExtractedSource(
            job_id=job_id,
            snapshot_id=snapshot_id,
            git_commit=identity["gitCommit"],
            archive_sha256=expected_digest,
            workspace=workspace,
            source_directory=source_directory,
            file_count=file_count,
            total_bytes=total_bytes,
        )

    except Exception as error:
        if created:
            try:
                shutil.rmtree(workspace)

            except OSError as cleanup_error:
                raise SourceExtractionError(
                    "Failed workspace requires manual cleanup."
                ) from cleanup_error

        if isinstance(error, SourceExtractionError):
            raise

        if isinstance(
            error,
            (
                SnapshotBindingError,
                OSError,
                ValueError,
                TypeError,
                UnicodeError,
                tarfile.TarError,
            ),
        ):
            raise SourceExtractionError(
                "Source extraction failed."
            ) from error

        raise
