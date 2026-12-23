import time

from fastapi import HTTPException

from app.api.engagements import current_scope_approval
from app.models.source_snapshot import SourceSnapshot
from app.services.snapshot_binding import snapshot_identity


REQUIRED_SOURCE_MODES = {
    "api_discovery",
    "source_sast",
    "sca_dependencies",
    "leak_detection",
}


def authorized_source_context(db, engagement, snapshot_id):
    now = int(time.time())

    if engagement.environment != "lab":
        raise HTTPException(
            409,
            "Only authorized lab assessments are supported.",
        )

    if "web" not in engagement.modules:
        raise HTTPException(
            409,
            "Web assessment module is not enabled.",
        )

    if engagement.expires_at <= now:
        raise HTTPException(
            409,
            "Assessment authorization has expired.",
        )

    if engagement.status != "active":
        raise HTTPException(
            409,
            "Engagement is not active.",
        )

    approval = current_scope_approval(db, engagement)

    if (
        approval is None
        or approval.status != "approved"
        or approval.decided_at is None
        or approval.decided_at > now
    ):
        raise HTTPException(
            409,
            "Current independent approval is required.",
        )

    policy = engagement.scope_policy
    modes = policy.get("allowedAssessmentModes")

    if (
        not isinstance(modes, list)
        or not all(isinstance(mode, str) for mode in modes)
        or not REQUIRED_SOURCE_MODES.issubset(set(modes))
    ):
        raise HTTPException(
            409,
            "Required source assessment modes are not authorized.",
        )

    binding = policy.get("sourceSnapshot")

    if (
        not isinstance(binding, dict)
        or binding.get("id") != snapshot_id
    ):
        raise HTTPException(
            409,
            "Requested snapshot is not bound to the approved scope.",
        )

    snapshot = db.get(SourceSnapshot, snapshot_id)

    if (
        snapshot is None
        or snapshot.engagement_id != engagement.id
        or snapshot_identity(snapshot) != binding
    ):
        raise HTTPException(
            409,
            "Registered snapshot identity mismatch.",
        )

    return approval, snapshot
