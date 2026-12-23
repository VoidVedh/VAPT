import re
import time

from app.models.audit_event import AuditEvent


ALLOWED_EVENTS = {
    "engagement.created",
    "scope.approved",
    "scope.rejected",
    "scope.revised",
}


def record_scope_event(
    db,
    *,
    actor,
    event_type,
    engagement_id,
    scope_digest,
    policy,
    approval_id,
    previous_scope_digest=None,
    previous_approval_id=None,
    previous_approval_status=None,
):
    if event_type not in ALLOWED_EVENTS:
        raise ValueError("Unsupported audit event.")

    if not re.fullmatch(r"[a-f0-9]{64}", scope_digest):
        raise ValueError("Invalid audit scope fingerprint.")

    details = {
        "approvalId": str(approval_id),
        "scopeRevision": policy.get("scopeRevision", 1),
        "allowedOrigins": policy["allowedOrigins"],
        "allowedAssessmentModes": policy["allowedAssessmentModes"],
        "androidPackageIds": policy["androidPackageIds"],
        "expiresAt": policy["expiresAt"],
    }

    if policy.get("sourceSnapshot") is not None:
        details["sourceSnapshot"] = dict(
            policy["sourceSnapshot"]
        )

    if previous_scope_digest is not None:
        details["previousScopeDigest"] = previous_scope_digest

    if previous_approval_id is not None:
        details["previousApprovalId"] = str(previous_approval_id)

    if previous_approval_status is not None:
        details["previousApprovalStatus"] = previous_approval_status

    event = AuditEvent(
        event_type=event_type,
        actor_id=actor.id,
        actor_role=actor.role,
        engagement_id=engagement_id,
        scope_digest=scope_digest,
        details=details,
        created_at=int(time.time()),
    )

    db.add(event)

    return event
