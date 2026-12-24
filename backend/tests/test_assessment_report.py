import pytest

from app.api.reports import (
    ReportRejected,
    summarize_findings,
)


def finding(review, remediation="not_submitted"):
    return {
        "reviewStatus": review,
        "remediationStatus": remediation,
    }


def test_empty_report():
    result = summarize_findings([])

    assert result["totalCandidates"] == 0
    assert result["confirmedOpen"] == 0


def test_verified_remediation_preserves_review():
    result = summarize_findings([
        finding("confirmed", "remediation_verified"),
        finding("pending_review"),
        finding("pending_review"),
        finding("pending_review"),
    ])

    assert result["totalCandidates"] == 4
    assert result["pendingReview"] == 3
    assert result["confirmedHistorically"] == 1
    assert result["verifiedRemediations"] == 1
    assert result["confirmedOpen"] == 0


@pytest.mark.parametrize("status", [
    "not_submitted",
    "awaiting_retest",
    "still_present",
    "inconclusive",
])
def test_unverified_remediation_remains_open(status):
    result = summarize_findings([
        finding("confirmed", status),
    ])

    assert result["confirmedOpen"] == 1
    assert result["verifiedRemediations"] == 0


def test_false_positive_is_not_confirmed():
    result = summarize_findings([
        finding("false_positive"),
    ])

    assert result["falsePositive"] == 1
    assert result["confirmedHistorically"] == 0


def test_unknown_review_status_rejected():
    with pytest.raises(ReportRejected):
        summarize_findings([
            finding("unknown"),
        ])
