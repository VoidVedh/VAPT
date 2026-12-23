from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.auth import envelope, require_roles
from app.database.session import get_db
from app.models.audit_event import AuditEvent


router = APIRouter(
    prefix="/api/v1",
    tags=["Audit Logs"],
)


@router.get("/audit-logs")
def list_audit_logs(
    limit: int = Query(default=50, ge=1, le=200),
    beforeId: int | None = Query(default=None, gt=0),
    engagementId: str | None = Query(default=None, max_length=36),
    db: Session = Depends(get_db),
    user=Depends(require_roles("administrator")),
):
    query = select(AuditEvent)

    if beforeId is not None:
        query = query.where(AuditEvent.id < beforeId)

    if engagementId is not None:
        query = query.where(
            AuditEvent.engagement_id == engagementId
        )

    query = query.order_by(
        AuditEvent.id.desc()
    ).limit(limit + 1)

    rows = db.scalars(query).all()

    has_more = len(rows) > limit
    rows = rows[:limit]

    records = []

    for event in rows:
        records.append({
            "id": event.id,
            "eventType": event.event_type,
            "actorId": event.actor_id,
            "actorRole": event.actor_role,
            "engagementId": event.engagement_id,
            "scopeDigest": event.scope_digest,
            "details": event.details,
            "createdAt": datetime.fromtimestamp(
                event.created_at,
                timezone.utc,
            ).isoformat(),
        })

    return envelope({
        "items": records,
        "nextBeforeId": rows[-1].id if has_more else None,
    })
