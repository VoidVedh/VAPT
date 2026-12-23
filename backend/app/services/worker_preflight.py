import shutil
import time

from dataclasses import dataclass

from fastapi import HTTPException

from app.models.assessment_job import AssessmentJob
from app.models.engagement import Engagement

from app.services import snapshot_storage

from app.services.assessment_authorization import (
    authorized_source_context,
)

from app.services.snapshot_binding import (
    snapshot_identity,
)

from app.services.source_extraction import (
    ExtractedSource,
    SourceExtractionError,
    extract_verified_snapshot,
    private_directory,
)

from app.services.worker_claim import JobClaim

from app.services.worker_lease import (
    LeaseRejected,
    LeaseRenewal,
    renew_worker_lease,
    validate_ownership,
)


@dataclass(frozen=True, slots=True)
class PreparedSource:
    source: ExtractedSource
    lease: LeaseRenewal


def discard_unexecuted_workspace(prepared):
    expected = (
        snapshot_storage.DATA_ROOT
        / "assessment-workspaces"
        / prepared.job_id
    )

    if prepared.workspace != expected:
        raise SourceExtractionError(
            "Unexpected workspace location."
        )

    private_directory(expected.parent)
    private_directory(expected)

    shutil.rmtree(expected)


def prepare_claimed_source(session_factory, claim):
    """
    Prepare the source of an authorized, claimed assessment.

    The session factory is trusted internal configuration.

    No application code or security scanner is executed.
    """

    if not isinstance(claim, JobClaim):
        raise TypeError(
            "A valid internal JobClaim is required."
        )

    # Check ownership and authorization before source access.
    with session_factory() as db:
        renew_worker_lease(
            db,
            claim,
        )

    # Load the exact registered snapshot.
    with session_factory() as db:
        job = db.get(
            AssessmentJob,
            claim.job_id,
        )

        validate_ownership(
            job,
            claim,
            int(time.time()),
        )

        engagement = db.get(
            Engagement,
            claim.engagement_id,
        )

        if engagement is None:
            raise LeaseRejected(
                "ENGAGEMENT_NOT_AVAILABLE"
            )

        if engagement.scope_digest != claim.scope_digest:
            raise LeaseRejected(
                "SCOPE_CHANGED"
            )

        try:
            approval, snapshot = authorized_source_context(
                db,
                engagement,
                claim.snapshot_id,
            )

        except HTTPException:
            raise LeaseRejected(
                "AUTHORIZATION_INVALID"
            ) from None

        if approval.id != claim.approval_id:
            raise LeaseRejected(
                "APPROVAL_CHANGED"
            )

        expected_identity = snapshot_identity(snapshot)

        db.expunge(snapshot)

    # Verify and extract outside the database transaction.
    prepared = extract_verified_snapshot(
        snapshot,
        claim.job_id,
    )

    try:
        if (
            prepared.snapshot_id
            != expected_identity["id"]
            or prepared.git_commit
            != expected_identity["gitCommit"]
            or prepared.archive_sha256
            != expected_identity["archiveSha256"]
        ):
            raise SourceExtractionError(
                "Prepared source identity mismatch."
            )

        # Authorization may have changed during extraction.
        with session_factory() as db:
            renewed = renew_worker_lease(
                db,
                claim,
            )

        return PreparedSource(
            source=prepared,
            lease=renewed,
        )

    except Exception:
        # No scanner has started, so discard only the workspace
        # created by this preparation attempt.
        try:
            discard_unexecuted_workspace(prepared)

        except (
            OSError,
            SourceExtractionError,
        ) as cleanup_error:
            raise SourceExtractionError(
                "Unexecuted workspace requires manual cleanup."
            ) from cleanup_error

        raise
