import hashlib
import io
import json
import stat
import tarfile

import pytest

from sqlalchemy.orm import Session

from app.models.source_snapshot import SourceSnapshot

from app.services import source_extraction as extraction

from app.services.source_extraction import (
    SourceExtractionError,
    extract_verified_snapshot,
    extract_regular_files,
    safe_member_parts,
)

if __package__:
    from .test_assessment_jobs import (
        lab, repository, job_lab,
        approved_job_lab, storage,
    )
    from .test_job_cancellation import queued_job
    from .test_worker_lease import claimed_job
    from .test_snapshot_binding import tamper_archive
else:
    from test_assessment_jobs import (
        lab, repository, job_lab,
        approved_job_lab, storage,
    )
    from test_job_cancellation import queued_job
    from test_worker_lease import claimed_job
    from test_snapshot_binding import tamper_archive


def registered_snapshot(claimed_job):
    lab, staged, _, _ = claimed_job

    with Session(lab["engine"]) as db:
        snapshot = db.get(
            SourceSnapshot,
            staged["data"]["snapshot_id"],
        )

        assert snapshot is not None

        db.expunge(snapshot)

        return snapshot


def workspace_path(claimed_job):
    _, _, job, _ = claimed_job

    return (
        storage.DATA_ROOT
        / "assessment-workspaces"
        / job["id"]
    )


def regular(name, content=b"synthetic test data"):
    return name, tarfile.REGTYPE, content


def make_archive(entries):
    buffer = io.BytesIO()

    with tarfile.open(
        fileobj=buffer,
        mode="w",
        format=tarfile.PAX_FORMAT,
    ) as archive:

        for name, kind, content in entries:
            member = tarfile.TarInfo(name)

            member.type = kind
            member.mode = 0o777
            member.mtime = 0

            if kind == tarfile.REGTYPE:
                member.size = len(content)

                archive.addfile(
                    member,
                    io.BytesIO(content),
                )

            else:
                if kind in (
                    tarfile.SYMTYPE,
                    tarfile.LNKTYPE,
                ):
                    member.linkname = "synthetic-target"

                archive.addfile(member)

    return buffer.getvalue()


def replace_registered_archive(
    claimed_job,
    entries,
):
    lab, staged, _, _ = claimed_job

    # Test-only replacement to exercise extraction validation
    # even when a malformed archive has matching metadata.
    content = make_archive(entries)

    staged["archive"].write_bytes(content)

    metadata = dict(staged["data"])

    metadata["archive_sha256"] = hashlib.sha256(
        content
    ).hexdigest()

    metadata["archive_size_bytes"] = len(content)
    metadata["file_count"] = len(entries)

    staged["manifest"].write_text(
        json.dumps(metadata),
        encoding="utf-8",
    )

    with Session(lab["engine"]) as db:
        snapshot = db.get(
            SourceSnapshot,
            metadata["snapshot_id"],
        )

        snapshot.archive_sha256 = (
            metadata["archive_sha256"]
        )

        snapshot.archive_size_bytes = len(content)

        db.commit()

    return registered_snapshot(claimed_job)


def test_exact_contents_and_private_permissions(
    claimed_job,
):
    _, staged, job, _ = claimed_job

    snapshot = registered_snapshot(
        claimed_job
    )

    result = extract_verified_snapshot(
        snapshot,
        job["id"],
    )

    assert result.workspace == workspace_path(
        claimed_job
    )

    assert result.git_commit == snapshot.git_commit
    assert result.archive_sha256 == snapshot.archive_sha256

    expected = {}

    with tarfile.open(
        staged["archive"],
        "r:",
    ) as archive:

        for member in archive:
            assert member.isfile()

            with archive.extractfile(member) as source:
                expected[member.name] = source.read()

    actual = {}

    for file in result.source_directory.rglob("*"):
        if file.is_file():
            name = str(
                file.relative_to(
                    result.source_directory
                )
            )

            actual[name] = file.read_bytes()

            assert stat.S_IMODE(
                file.stat().st_mode
            ) == 0o600

        elif file.is_dir():
            assert stat.S_IMODE(
                file.stat().st_mode
            ) == 0o700

    assert actual == expected

    assert result.file_count == len(expected)

    assert result.total_bytes == sum(
        len(content)
        for content in expected.values()
    )

    assert not (
        result.workspace / ".snapshot.tar"
    ).exists()


def test_existing_workspace_is_preserved(
    claimed_job,
):
    _, _, job, _ = claimed_job

    snapshot = registered_snapshot(
        claimed_job
    )

    result = extract_verified_snapshot(
        snapshot,
        job["id"],
    )

    marker = result.workspace / "preserve.txt"

    marker.write_text(
        "original workspace",
        encoding="utf-8",
    )

    with pytest.raises(SourceExtractionError):
        extract_verified_snapshot(
            snapshot,
            job["id"],
        )

    assert marker.read_text() == "original workspace"

    assert result.source_directory.is_dir()


def test_modified_archive_rejected(claimed_job):
    _, staged, job, _ = claimed_job

    snapshot = registered_snapshot(
        claimed_job
    )

    tamper_archive(staged)

    with pytest.raises(SourceExtractionError):
        extract_verified_snapshot(
            snapshot,
            job["id"],
        )

    assert not workspace_path(claimed_job).exists()


def test_archive_changed_after_verification_rejected(
    claimed_job,
    monkeypatch,
):
    _, staged, job, _ = claimed_job

    snapshot = registered_snapshot(
        claimed_job
    )

    original = extraction.verify_registered_snapshot

    def changed_after_verification(record):
        identity = original(record)

        tamper_archive(staged)

        return identity

    monkeypatch.setattr(
        extraction,
        "verify_registered_snapshot",
        changed_after_verification,
    )

    with pytest.raises(
        SourceExtractionError,
        match="integrity verification failed",
    ):
        extract_verified_snapshot(
            snapshot,
            job["id"],
        )

    assert not workspace_path(claimed_job).exists()


@pytest.mark.parametrize(
    "name",
    [
        "../outside.php",
        "/outside.php",
        "nested/../file.php",
        "nested//file.php",
        ".git/config",
        "nested/.GIT/config",
        "nested\\file.php",
        "file\nname.php",
    ],
)
def test_unsafe_path_rejected(name):
    with pytest.raises(SourceExtractionError):
        safe_member_parts(name)


@pytest.mark.parametrize(
    "kind",
    [
        tarfile.DIRTYPE,
        tarfile.SYMTYPE,
        tarfile.LNKTYPE,
        tarfile.FIFOTYPE,
        tarfile.CHRTYPE,
        tarfile.BLKTYPE,
    ],
)
def test_nonregular_archive_members_rejected(
    tmp_path,
    kind,
):
    source = tmp_path / "source"
    source.mkdir(mode=0o700)

    content = make_archive([
        ("nonregular", kind, b""),
    ])

    with pytest.raises(SourceExtractionError):
        extract_regular_files(
            io.BytesIO(content),
            source,
        )

    assert list(source.iterdir()) == []


@pytest.mark.parametrize(
    "limit_name, limit, entries",
    [
        (
            "MAX_FILE_BYTES",
            3,
            [regular("file.php", b"1234")],
        ),
        (
            "MAX_TOTAL_BYTES",
            3,
            [
                regular("first.php", b"12"),
                regular("second.php", b"34"),
            ],
        ),
        (
            "MAX_FILES",
            1,
            [
                regular("first.php", b"1"),
                regular("second.php", b"2"),
            ],
        ),
    ],
)
def test_extraction_limits(
    tmp_path,
    monkeypatch,
    limit_name,
    limit,
    entries,
):
    source = tmp_path / "source"
    source.mkdir(mode=0o700)

    monkeypatch.setattr(
        extraction,
        limit_name,
        limit,
    )

    with pytest.raises(SourceExtractionError):
        extract_regular_files(
            io.BytesIO(make_archive(entries)),
            source,
        )


@pytest.mark.parametrize(
    "entries",
    [
        [
            regular("valid.php"),
            regular("../escape.php"),
        ],
        [
            regular("duplicate.php"),
            regular("duplicate.php"),
        ],
        [
            regular("collision"),
            regular("collision/file.php"),
        ],
        [
            regular("valid.php"),
            ("invalid-link", tarfile.SYMTYPE, b""),
        ],
    ],
)
def test_invalid_archive_cleans_new_workspace(
    claimed_job,
    entries,
):
    _, _, job, _ = claimed_job

    snapshot = replace_registered_archive(
        claimed_job,
        entries,
    )

    identity = extraction.verify_registered_snapshot(
        snapshot
    )

    assert (
        identity["archiveSha256"]
        == snapshot.archive_sha256
    )

    with pytest.raises(SourceExtractionError):
        extract_verified_snapshot(
            snapshot,
            job["id"],
        )

    assert not workspace_path(claimed_job).exists()

    assert not (
        storage.DATA_ROOT / "escape.php"
    ).exists()


def test_archive_size_limit_rejected(
    claimed_job,
    monkeypatch,
):
    _, _, job, _ = claimed_job

    snapshot = registered_snapshot(
        claimed_job
    )

    monkeypatch.setattr(
        extraction,
        "MAX_ARCHIVE_BYTES",
        1,
    )

    with pytest.raises(SourceExtractionError):
        extract_verified_snapshot(
            snapshot,
            job["id"],
        )

    assert not workspace_path(claimed_job).exists()


def test_existing_workspace_symlink_preserved(
    claimed_job,
    tmp_path,
):
    _, _, job, _ = claimed_job

    snapshot = registered_snapshot(
        claimed_job
    )

    outside = tmp_path / "outside"
    outside.mkdir(mode=0o700)

    marker = outside / "preserve.txt"

    marker.write_text(
        "existing data",
        encoding="utf-8",
    )

    workspace = workspace_path(claimed_job)

    workspace.parent.mkdir(
        mode=0o700,
        exist_ok=True,
    )

    workspace.symlink_to(
        outside,
        target_is_directory=True,
    )

    with pytest.raises(SourceExtractionError):
        extract_verified_snapshot(
            snapshot,
            job["id"],
        )

    assert workspace.is_symlink()
    assert marker.read_text() == "existing data"


def test_nonprivate_storage_rejected(claimed_job):
    _, _, job, _ = claimed_job

    snapshot = registered_snapshot(
        claimed_job
    )

    storage.DATA_ROOT.chmod(0o755)

    try:
        with pytest.raises(SourceExtractionError):
            extract_verified_snapshot(
                snapshot,
                job["id"],
            )

    finally:
        storage.DATA_ROOT.chmod(0o700)

    assert not workspace_path(claimed_job).exists()


def test_empty_archive_rejected(tmp_path):
    source = tmp_path / "source"
    source.mkdir(mode=0o700)

    with pytest.raises(
        SourceExtractionError,
        match="empty",
    ):
        extract_regular_files(
            io.BytesIO(make_archive([])),
            source,
        )
