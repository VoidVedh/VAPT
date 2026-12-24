import pytest

from pydantic import ValidationError

from app.schemas.finding_remediation import (
    RemediationSubmissionRequest,
)


def valid_request(**changes):
    payload = {
        "expectedReviewRevision": 1,
        "expectedRemediationRevision": 0,
        "proposedGitCommit": "a" * 40,
        "note": "Updated dependency in proposed source commit.",
    }

    payload.update(changes)

    return RemediationSubmissionRequest(**payload)


def test_valid_remediation_submission():
    result = valid_request()

    assert result.expectedReviewRevision == 1
    assert result.expectedRemediationRevision == 0
    assert len(result.proposedGitCommit) == 40


def test_sha256_commit_supported():
    assert len(
        valid_request(proposedGitCommit="a" * 64)
        .proposedGitCommit
    ) == 64


@pytest.mark.parametrize("changes", [
    {"expectedReviewRevision": 0},
    {"expectedReviewRevision": "1"},
    {"expectedRemediationRevision": -1},
    {"expectedRemediationRevision": True},
    {"proposedGitCommit": "main"},
    {"proposedGitCommit": "A" * 40},
    {"proposedGitCommit": "g" * 40},
    {"proposedGitCommit": "a" * 39},
    {"note": "short"},
    {"note": "a" * 4001},
    {"developerId": "spoofed-identity"},
    {"status": "resolved"},
])
def test_invalid_submission_rejected(changes):
    with pytest.raises(ValidationError):
        valid_request(**changes)


def test_null_character_rejected():
    with pytest.raises(ValidationError):
        valid_request(
            note="Invalid note containing " + chr(0)
        )


from types import SimpleNamespace

from app.services.finding_remediation import (
    RemediationRejected,
    validate_submission,
)


def test_remediation_revision_progression():
    review = SimpleNamespace(
        revision=1,
        decision="confirmed",
    )

    snapshot = SimpleNamespace(git_commit="b" * 40)

    assert validate_submission(
        review, None, snapshot, valid_request()
    ) == 1

    previous = SimpleNamespace(revision=1)

    assert validate_submission(
        review,
        previous,
        snapshot,
        valid_request(expectedRemediationRevision=1),
    ) == 2


@pytest.mark.parametrize("changes,reason", [
    (
        {"expectedReviewRevision": 2},
        "STALE_REVIEW_REVISION",
    ),
    (
        {"expectedRemediationRevision": 1},
        "STALE_REMEDIATION_REVISION",
    ),
    (
        {"proposedGitCommit": "b" * 40},
        "ORIGINAL_COMMIT_UNCHANGED",
    ),
])
def test_invalid_remediation_transition(changes, reason):
    review = SimpleNamespace(
        revision=1,
        decision="confirmed",
    )

    snapshot = SimpleNamespace(git_commit="b" * 40)

    with pytest.raises(RemediationRejected) as error:
        validate_submission(
            review,
            None,
            snapshot,
            valid_request(**changes),
        )

    assert error.value.reason == reason


def test_unconfirmed_finding_rejected():
    review = SimpleNamespace(
        revision=1,
        decision="false_positive",
    )

    snapshot = SimpleNamespace(git_commit="b" * 40)

    with pytest.raises(RemediationRejected):
        validate_submission(
            review, None, snapshot, valid_request()
        )
