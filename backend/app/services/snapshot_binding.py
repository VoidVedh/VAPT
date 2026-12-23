from app.services import snapshot_storage
from app.services.source_snapshot import SnapshotError


class SnapshotBindingError(Exception):
    """Registered source snapshot could not be verified."""


def snapshot_identity(snapshot):
    return {
        "id": snapshot.id,
        "gitCommit": snapshot.git_commit,
        "archiveSha256": snapshot.archive_sha256,
        "archiveSizeBytes": snapshot.archive_size_bytes,
    }


def verify_registered_snapshot(snapshot):
    try:
        metadata = snapshot_storage.verify_staged_snapshot(
            snapshot.id
        )

        expected = {
            "snapshot_id": snapshot.id,
            "engagement_id": snapshot.engagement_id,
            "git_commit": snapshot.git_commit,
            "archive_sha256": snapshot.archive_sha256,
            "archive_size_bytes": snapshot.archive_size_bytes,
        }

        if any(
            metadata.get(key) != value
            for key, value in expected.items()
        ):
            raise SnapshotBindingError(
                "Registered snapshot metadata mismatch."
            )

    except (
        SnapshotError,
        OSError,
        ValueError,
        TypeError,
        KeyError,
        AttributeError,
    ) as error:
        raise SnapshotBindingError(
            "Snapshot integrity verification failed."
        ) from error

    return snapshot_identity(snapshot)
