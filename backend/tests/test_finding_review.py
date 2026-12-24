from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.schemas.finding_review import FindingReviewRequest
from app.services.finding_review import (
    ReviewRejected,
    review_status,
    validate_transition,
)


def request(revision, decision, severity=None):
    return FindingReviewRequest(
        expectedRevision=revision,
        decision=decision,
        severity=severity,
        note="Synthetic review justification.",
    )


def previous(revision, decision):
    return SimpleNamespace(
        revision=revision,
        decision=decision,
    )


def test_initial_pending_state():
    assert review_status(None) == "pending_review"


@pytest.mark.parametrize(
    "decision,severity",
    [
        ("confirmed", "high"),
        ("false_positive", None),
    ],
)
def test_valid_initial_review(decision, severity):
    assert validate_transition(
        None,
        request(0, decision, severity),
    ) == 1


def test_initial_reopen_rejected():
    with pytest.raises(
        ReviewRejected,
        match="INVALID_REVIEW_TRANSITION",
    ):
        validate_transition(
            None,
            request(0, "reopened"),
        )


def test_stale_revision_rejected():
    with pytest.raises(
        ReviewRejected,
        match="STALE_REVIEW_REVISION",
    ):
        validate_transition(
            previous(1, "confirmed"),
            request(0, "reopened"),
        )


def test_direct_decision_overwrite_rejected():
    with pytest.raises(
        ReviewRejected,
        match="INVALID_REVIEW_TRANSITION",
    ):
        validate_transition(
            previous(1, "confirmed"),
            request(1, "false_positive"),
        )


@pytest.mark.parametrize(
    "decision",
    ["confirmed", "false_positive"],
)
def test_reopening_allowed(decision):
    assert validate_transition(
        previous(1, decision),
        request(1, "reopened"),
    ) == 2


def test_reopened_finding_returns_to_pending():
    assert review_status(
        previous(2, "reopened")
    ) == "pending_review"


def test_reopened_finding_can_be_reviewed():
    assert validate_transition(
        previous(2, "reopened"),
        request(2, "confirmed", "medium"),
    ) == 3


def test_confirmation_requires_severity():
    with pytest.raises(ValidationError):
        request(0, "confirmed")


@pytest.mark.parametrize(
    "decision",
    ["false_positive", "reopened"],
)
def test_nonconfirmed_severity_rejected(decision):
    with pytest.raises(ValidationError):
        request(1, decision, "high")


def test_client_cannot_choose_developer():
    with pytest.raises(ValidationError):
        FindingReviewRequest(
            expectedRevision=0,
            decision="confirmed",
            severity="high",
            note="Synthetic review justification.",
            assignedDeveloperId="unauthorized",
        )


def test_short_justification_rejected():
    with pytest.raises(ValidationError):
        FindingReviewRequest(
            expectedRevision=0,
            decision="false_positive",
            note="test",
        )
