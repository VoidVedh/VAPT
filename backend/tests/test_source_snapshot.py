import subprocess
import tarfile

import pytest

from app.services import source_snapshot
from app.services.source_snapshot import (
    build_source_snapshot,
    SnapshotError,
)


def git(repository, *arguments):
    subprocess.run(
        [
            "git",
            "-C",
            str(repository),
            "-c",
            "user.name=Snapshot Test",
            "-c",
            "user.email=snapshot@example.com",
            "-c",
            "commit.gpgsign=false",
            "-c",
            "core.hooksPath=/dev/null",
            *arguments,
        ],
        check=True,
        capture_output=True,
    )


@pytest.fixture
def repository(tmp_path):
    repo = tmp_path / "repository"
    repo.mkdir()

    git(repo, "init", "-q", "--template=")

    (repo / "application.php").write_text(
        "<?php echo 'Original committed content';"
    )

    (repo / ".gitattributes").write_text(
        "application.php export-ignore\n"
    )

    git(repo, "add", ".")
    git(repo, "commit", "-m", "Synthetic test source")

    return repo


def test_exact_committed_contents(repository, tmp_path):
    (repository / "application.php").write_text(
        "<?php echo 'Modified working tree';"
    )

    (repository / "untracked.txt").write_text("Untracked")

    destination = tmp_path / "snapshot.tar"

    result = build_source_snapshot(
        repository,
        destination,
    )

    with tarfile.open(destination) as archive:
        names = archive.getnames()

        assert "application.php" in names
        assert "untracked.txt" not in names

        content = archive.extractfile(
            "application.php"
        ).read()

        assert content == (
            b"<?php echo 'Original committed content';"
        )

    assert result["file_count"] == 2
    assert len(result["archive_sha256"]) == 64


def test_snapshot_is_reproducible(repository, tmp_path):
    first = build_source_snapshot(
        repository,
        tmp_path / "first.tar",
    )

    second = build_source_snapshot(
        repository,
        tmp_path / "second.tar",
    )

    assert first == second


def test_symlink_rejected(repository, tmp_path):
    link = repository / "source-link"

    link.symlink_to("application.php")

    git(repository, "add", "source-link")
    git(repository, "commit", "-m", "Test symlink")

    destination = tmp_path / "snapshot.tar"

    with pytest.raises(SnapshotError, match="Unsupported Git entry"):
        build_source_snapshot(repository, destination)

    assert not destination.exists()


def test_non_repository_rejected(tmp_path):
    with pytest.raises(SnapshotError):
        build_source_snapshot(
            tmp_path,
            tmp_path / "snapshot.tar",
        )


def test_existing_archive_preserved(repository, tmp_path):
    destination = tmp_path / "snapshot.tar"

    destination.write_bytes(b"existing artifact")

    with pytest.raises(FileExistsError):
        build_source_snapshot(repository, destination)

    assert destination.read_bytes() == b"existing artifact"


def test_size_limit_enforced(repository, tmp_path, monkeypatch):
    monkeypatch.setattr(
        source_snapshot,
        "MAX_TOTAL_BYTES",
        1,
    )

    destination = tmp_path / "snapshot.tar"

    with pytest.raises(SnapshotError, match="size limit"):
        build_source_snapshot(repository, destination)

    assert not destination.exists()


def test_subdirectory_rejected(repository, tmp_path):
    folder = repository / "nested"
    folder.mkdir()

    with pytest.raises(
        SnapshotError,
        match="Git repository root",
    ):
        build_source_snapshot(
            folder,
            tmp_path / "snapshot.tar",
        )
