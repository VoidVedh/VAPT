import time

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.auth import (
    envelope,
    get_auth_context,
    require_roles,
)

from app.api.engagements import (
    accessible,
    current_scope_approval,
    digest_scope,
    iso_time,
)

from app.database.session import get_db
from app.models.engagement import Engagement
from app.models.source_snapshot import SourceSnapshot
from app.models.audit_event import AuditEvent

from app.services.source_snapshot import SnapshotError
from app.services.snapshot_storage import verify_staged_snapshot


router = APIRouter(
    prefix="/api/v1",
    tags=["Source Snapshots"],
)


class RegisterSnapshotRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshotId: UUID

    expectedScopeDigest: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )


def serialize_snapshot(snapshot):
    return {
        "id": snapshot.id,
        "engagementId": snapshot.engagement_id,
        "gitCommit": snapshot.git_commit,
        "archiveSha256": snapshot.archive_sha256,
        "archiveSizeBytes": snapshot.archive_size_bytes,
        "createdById": snapshot.created_by_id,
        "createdAt": iso_time(snapshot.created_at),
    }


@router.post(
    "/engagements/{engagement_id}/source-snapshots",
    status_code=201,
)
def register_snapshot(
    engagement_id: UUID,
    payload: RegisterSnapshotRequest,
    db: Session = Depends(get_db),
    user=Depends(require_roles("pentester")),
):
    eng = db.get(Engagement, str(engagement_id))

    if eng is None or eng.lead_pentester_id != user.id:
        raise HTTPException(404, "Engagement not found.")

    if (
        eng.environment != "lab"
        or "web" not in eng.modules
        or eng.expires_at <= int(time.time())
        or eng.status not in ("active", "awaiting_approval")
        or current_scope_approval(db, eng) is None
    ):
        raise HTTPException(409, "Engagement is unavailable.")

    if (
        payload.expectedScopeDigest != eng.scope_digest
        or digest_scope(eng.scope_policy) != eng.scope_digest
    ):
        raise HTTPException(409, "Scope has changed.")

    snapshot_id = str(payload.snapshotId)

    try:
        metadata = verify_staged_snapshot(snapshot_id)

    except FileNotFoundError:
        raise HTTPException(404, "Staged snapshot not found.")

    except (SnapshotError, OSError, ValueError, TypeError):
        raise HTTPException(
            409,
            "Source snapshot verification failed.",
        )

    if metadata["engagement_id"] != eng.id:
        raise HTTPException(404, "Snapshot not found.")

    now = int(time.time())

    changed = db.execute(
        update(Engagement)
        .where(
            Engagement.id == eng.id,
            Engagement.lead_pentester_id == user.id,
            Engagement.scope_digest == payload.expectedScopeDigest,
            Engagement.expires_at > now,
            Engagement.status.in_(
                ["active", "awaiting_approval"]
            ),
        )
        .values(scope_digest=payload.expectedScopeDigest)
        .execution_options(synchronize_session=False)
    )

    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Engagement state changed.")

    if db.get(SourceSnapshot, snapshot_id) is not None:
        db.rollback()
        raise HTTPException(
            409,
            "Snapshot is already registered.",
        )

    snapshot = SourceSnapshot(
        id=snapshot_id,
        engagement_id=eng.id,
        created_by_id=user.id,
        git_commit=metadata["git_commit"],
        archive_sha256=metadata["archive_sha256"],
        archive_size_bytes=metadata["archive_size_bytes"],
        created_at=now,
    )

    db.add(snapshot)

    db.add(AuditEvent(
        event_type="source_snapshot.registered",
        actor_id=user.id,
        actor_role=user.role,
        engagement_id=eng.id,
        scope_digest=eng.scope_digest,
        details={
            "snapshotId": snapshot_id,
            "gitCommit": metadata["git_commit"],
            "archiveSha256": metadata["archive_sha256"],
            "archiveSizeBytes": metadata["archive_size_bytes"],
            "fileCount": metadata["file_count"],
        },
        created_at=now,
    ))

    try:
        db.commit()

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            409,
            "Snapshot registration conflict.",
        )

    return envelope(serialize_snapshot(snapshot))


@router.get("/engagements/{engagement_id}/source-snapshots")
def list_snapshots(
    engagement_id: UUID,
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    eng = db.scalar(
        accessible(
            select(Engagement).where(
                Engagement.id == str(engagement_id)
            ),
            auth[1],
        )
    )

    if eng is None:
        raise HTTPException(404, "Engagement not found.")

    snapshots = db.scalars(
        select(SourceSnapshot)
        .where(SourceSnapshot.engagement_id == eng.id)
        .order_by(
            SourceSnapshot.created_at.desc(),
            SourceSnapshot.id,
        )
    ).all()

    return envelope([
        serialize_snapshot(snapshot)
        for snapshot in snapshots
    ])
