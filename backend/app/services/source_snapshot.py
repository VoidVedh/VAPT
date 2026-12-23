import hashlib
import io
import os
import re
import shutil
import subprocess
import tarfile

from pathlib import Path


MAX_FILES = 10000
MAX_FILE_BYTES = 10 * 1024 * 1024
MAX_TOTAL_BYTES = 100 * 1024 * 1024
MAX_ARCHIVE_BYTES = 128 * 1024 * 1024


class SnapshotError(Exception):
    pass


def git_read(repository, *arguments):
    executable = shutil.which("git")

    if not executable:
        raise SnapshotError("Git is unavailable.")

    environment = {
        "PATH": os.environ.get("PATH", "/usr/bin:/bin"),
        "LC_ALL": "C",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": "/dev/null",
        "GIT_NO_REPLACE_OBJECTS": "1",
        "GIT_NO_LAZY_FETCH": "1",
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_ALLOW_PROTOCOL": "",
    }

    try:
        result = subprocess.run(
            [
                executable,
                "-C",
                str(repository),
                "--no-pager",
                *arguments,
            ],
            env=environment,
            capture_output=True,
            check=True,
            timeout=30,
        )

        return result.stdout

    except (OSError, subprocess.SubprocessError) as error:
        raise SnapshotError(
            "Git repository inspection failed."
        ) from error


def validate_file_name(name):
    parts = name.split("/")

    if (
        not name
        or len(name.encode("utf-8")) > 1024
        or "\\" in name
        or any(ord(char) < 32 or ord(char) == 127 for char in name)
        or any(
            part in ("", ".", "..")
            or part.casefold() == ".git"
            for part in parts
        )
    ):
        raise SnapshotError(
            "Unsupported source filename."
        )


def inspect_tree(repository, commit):
    output = git_read(
        repository,
        "ls-tree",
        "-r",
        "-l",
        "-z",
        "--full-tree",
        commit,
    )

    entries = []
    total_bytes = 0

    for record in output.split(b"\0"):
        if not record:
            continue

        try:
            metadata, raw_name = record.split(b"\t", 1)
            mode, object_type, object_id, raw_size = metadata.split()

            name = raw_name.decode("utf-8")

        except (ValueError, UnicodeDecodeError) as error:
            raise SnapshotError(
                "Invalid Git tree entry."
            ) from error

        if (
            mode not in (b"100644", b"100755")
            or object_type != b"blob"
        ):
            raise SnapshotError(
                "Unsupported Git entry: symlink or submodule."
            )

        validate_file_name(name)

        oid = object_id.decode("ascii")

        if (
            not re.fullmatch(r"[a-f0-9]{40}|[a-f0-9]{64}", oid)
            or len(oid) != len(commit)
        ):
            raise SnapshotError("Invalid Git object identifier.")

        size = int(raw_size)

        if size < 0 or size > MAX_FILE_BYTES:
            raise SnapshotError("Source file size limit exceeded.")

        total_bytes += size

        if total_bytes > MAX_TOTAL_BYTES:
            raise SnapshotError("Source snapshot size limit exceeded.")

        entries.append((name, oid, size))

        if len(entries) > MAX_FILES:
            raise SnapshotError("Source file count limit exceeded.")

    if not entries:
        raise SnapshotError("No committed source files found.")

    return sorted(entries)


def build_source_snapshot(repository, destination):
    repository = Path(repository).resolve()
    destination = Path(destination)

    if not repository.is_dir():
        raise SnapshotError("Source repository does not exist.")

    root = Path(
        git_read(
            repository,
            "rev-parse",
            "--show-toplevel",
        ).decode("utf-8").strip()
    ).resolve()

    if root != repository:
        raise SnapshotError(
            "Source must be a Git repository root."
        )

    commit = git_read(
        repository,
        "rev-parse",
        "--verify",
        "HEAD^{commit}",
    ).decode("ascii").strip()

    if not re.fullmatch(
        r"[a-f0-9]{40}|[a-f0-9]{64}",
        commit,
    ):
        raise SnapshotError("Invalid Git commit.")

    entries = inspect_tree(repository, commit)

    fd = os.open(
        destination,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600,
    )

    try:
        with os.fdopen(fd, "wb") as output:
            with tarfile.open(
                fileobj=output,
                mode="w",
                format=tarfile.PAX_FORMAT,
            ) as archive:

                for name, object_id, size in entries:
                    data = git_read(
                        repository,
                        "cat-file",
                        "blob",
                        object_id,
                    )

                    if len(data) != size:
                        raise SnapshotError(
                            "Git object size mismatch."
                        )

                    algorithm = (
                        "sha1" if len(object_id) == 40
                        else "sha256"
                    )

                    digest = hashlib.new(algorithm)

                    digest.update(
                        f"blob {size}\0".encode("ascii")
                    )

                    digest.update(data)

                    if digest.hexdigest() != object_id:
                        raise SnapshotError(
                            "Git object integrity mismatch."
                        )

                    info = tarfile.TarInfo(name=name)
                    info.size = size
                    info.mode = 0o600
                    info.mtime = 0
                    info.uid = 0
                    info.gid = 0

                    archive.addfile(
                        info,
                        io.BytesIO(data),
                    )

            output.flush()
            os.fsync(output.fileno())

        archive_size = destination.stat().st_size

        if archive_size > MAX_ARCHIVE_BYTES:
            raise SnapshotError(
                "Generated archive size limit exceeded."
            )

        with destination.open("rb") as file:
            archive_hash = hashlib.file_digest(
                file,
                "sha256",
            ).hexdigest()

        return {
            "git_commit": commit,
            "archive_sha256": archive_hash,
            "archive_size_bytes": archive_size,
            "file_count": len(entries),
        }

    except BaseException:
        destination.unlink(missing_ok=True)
        raise
