import hashlib
import json
import time

from datetime import datetime, time as day_time, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.api.auth import (
    envelope,
    get_auth_context,
    require_roles,
)
from app.database.session import get_db
from app.models.engagement import Engagement, ScopeApproval
from app.models.user import User

from app.services.job_invalidation import (
    block_superseded_queued_jobs,
)
from app.models.source_snapshot import SourceSnapshot
from app.services.snapshot_binding import (
    SnapshotBindingError,
    snapshot_identity,
    verify_registered_snapshot,
)
from app.services.audit import record_scope_event
from app.schemas.approval import (
    ScopeDecisionRequest,
    ScopeRevisionRequest,
)
from app.schemas.engagement import (
    CreateEngagementRequest,
    normalize_origins,
)


router = APIRouter(
    prefix="/api/v1",
    tags=["Engagements"],
)


def iso_time(timestamp):
    return datetime.fromtimestamp(
        timestamp, timezone.utc
    ).isoformat()


def digest_scope(policy):
    encoded = json.dumps(
        policy,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")

    return hashlib.sha256(encoded).hexdigest()


def checked_member(db, user_id, expected_role):
    user = db.get(User, str(user_id))

    if not user or user.status != "active" or user.role != expected_role:
        raise HTTPException(
            status_code=422,
            detail=f"An active {expected_role} account is required.",
        )

    return user


def accessible(query, user):
    if user.role == "administrator":
        return query

    return query.where(or_(
        Engagement.lead_pentester_id == user.id,
        Engagement.owner_developer_id == user.id,
        Engagement.approver_id == user.id,
    ))


def current_scope_approval(db, eng):
    policy = eng.scope_policy

    try:
        if digest_scope(policy) != eng.scope_digest:
            return None

        expected = {
            "engagementId": eng.id,
            "environment": eng.environment,
            "modules": eng.modules,
            "leadPentesterId": eng.lead_pentester_id,
            "ownerDeveloperId": eng.owner_developer_id,
            "approverId": eng.approver_id,
            "expiresAt": iso_time(eng.expires_at),
            "allowCrossOriginRedirects": False,
        }

        if any(
            policy.get(key) != value
            for key, value in expected.items()
        ):
            return None

        if "sourceSnapshot" in policy:
            binding = policy["sourceSnapshot"]

            if (
                "web" not in eng.modules
                or not isinstance(binding, dict)
                or not isinstance(binding.get("id"), str)
            ):
                return None

            snapshot = db.get(
                SourceSnapshot,
                binding["id"],
            )

            if (
                snapshot is None
                or snapshot.engagement_id != eng.id
                or snapshot_identity(snapshot) != binding
            ):
                return None

        members = [
            (eng.lead_pentester_id, "pentester"),
            (eng.owner_developer_id, "developer"),
            (eng.approver_id, "approver"),
        ]

        if len({member[0] for member in members}) != 3:
            return None

        for user_id, role in members:
            member = db.get(User, user_id)

            if (
                member is None
                or member.status != "active"
                or member.role != role
            ):
                return None

    except (TypeError, ValueError, AttributeError):
        return None

    records = db.scalars(
        select(ScopeApproval).where(
            ScopeApproval.engagement_id == eng.id,
            ScopeApproval.scope_digest == eng.scope_digest,
            ScopeApproval.status != "invalidated",
        )
    ).all()

    if len(records) != 1:
        return None

    approval = records[0]

    if (
        approval.requested_by_id != eng.lead_pentester_id
        or approval.approver_id != eng.approver_id
        or approval.requested_by_id == approval.approver_id
    ):
        return None

    return approval


def serialize_engagement(db, eng):
    expired = eng.expires_at <= int(time.time())

    approval = current_scope_approval(db, eng)

    approved = (
        not expired
        and approval is not None
        and approval.status == "approved"
        and approval.decided_at is not None
        and eng.status == "active"
    )

    if expired:
        authorization_status = "expired"
    elif approved:
        authorization_status = "approved"
    elif approval and approval.status == "rejected":
        authorization_status = "rejected"
    else:
        authorization_status = "pending_approval"

    lead = db.get(User, eng.lead_pentester_id)
    developer = db.get(User, eng.owner_developer_id)
    approver = db.get(User, eng.approver_id)

    policy = dict(eng.scope_policy)

    policy["authorization"] = {
        "approved": approved,
        "approvalReference": policy["approvalReference"],
        "approverName": approver.name if approved else None,
        "approvedAt": (
            iso_time(approval.decided_at)
            if approved else None
        ),
        "expiresAt": iso_time(eng.expires_at),
        "status": authorization_status,
    }

    policy["sourceSnapshotStatus"] = "unavailable"
    policy["sourceSnapshotNote"] = (
        "No source snapshot bound to the current scope."
    )

    if (
        current_scope_approval(db, eng) is not None
        and policy.get("sourceSnapshot") is not None
    ):
        policy["sourceSnapshotStatus"] = "verified_available"
        policy["sourceSnapshotNote"] = (
            "Registered snapshot previously verified and bound "
            "to this scope. Integrity must be rechecked before execution."
        )

    return {
        "id": eng.id,
        "code": f"ENG-{eng.id[:8].upper()}",
        "name": eng.name,
        "application": eng.application,
        "organization": eng.organization,
        "stack": eng.stack,
        "environment": eng.environment,
        "modules": eng.modules,
        "status": eng.status,
        "authorizationStatus": authorization_status,
        "leadPentester": lead.name,
        "leadPentesterId": lead.id,
        "ownerDeveloper": developer.name,
        "ownerDeveloperId": developer.id,
        "approver": approver.name,
        "approverId": approver.id,
        "startDate": iso_time(eng.created_at)[:10],
        "targetEndDate": iso_time(eng.expires_at)[:10],
        "candidateCount": 0,
        "validatedCount": 0,
        "criticalHighValidated": 0,
        "remediatedCount": 0,
        "coveragePercent": 0,
        "coverageNote": "No assessments have been executed.",
        "scopeDigest": eng.scope_digest,
        "scopePolicy": policy,
    }


@router.get("/engagements/team-options")
def team_options(
    db: Session = Depends(get_db),
    user=Depends(require_roles("administrator", "pentester")),
):
    members = db.scalars(
        select(User).where(
            User.status == "active",
            User.role.in_(["pentester", "developer", "approver"]),
        )
    ).all()

    return envelope([
        {"id": m.id, "name": m.name, "role": m.role}
        for m in members
    ])


@router.post("/engagements", status_code=201)
def create_engagement(
    payload: CreateEngagementRequest,
    db: Session = Depends(get_db),
    user=Depends(require_roles("pentester")),
):
    if str(payload.leadPentester) != user.id:
        raise HTTPException(
            status_code=403,
            detail="Only the assigned lead pentester may create this engagement.",
        )

    checked_member(db, payload.leadPentester, "pentester")
    developer = checked_member(db, payload.ownerDeveloper, "developer")
    approver = checked_member(db, payload.approver, "approver")

    now = int(time.time())

    expires = int(datetime.combine(
        payload.expiresAt,
        day_time(23, 59, 59),
        tzinfo=timezone.utc,
    ).timestamp())

    if expires <= now:
        raise HTTPException(422, "Authorization has expired.")

    engagement_id = str(uuid4())

    modes = []

    if "web" in payload.modules:
        modes = [
            "api_discovery",
            "source_sast",
            "sca_dependencies",
            "leak_detection",
        ]

    policy = {
        "schemaVersion": 1,
        "engagementId": engagement_id,
        "environment": payload.environment,
        "modules": sorted(payload.modules),
        "allowedOrigins": normalize_origins(payload.allowedOriginsText),
        "excludedPaths": [],
        "allowedAssessmentModes": modes,
        "allowCrossOriginRedirects": False,
        "androidPackageIds": (
            [payload.androidPackageId]
            if "android" in payload.modules else []
        ),
        "approvalReference": payload.approvalReference,
        "expiresAt": iso_time(expires),
        "leadPentesterId": user.id,
        "ownerDeveloperId": developer.id,
        "approverId": approver.id,
    }

    digest = digest_scope(policy)

    eng = Engagement(
        id=engagement_id,
        name=payload.name,
        application=payload.application,
        organization=payload.organization,
        stack=payload.stack,
        environment=payload.environment,
        modules=sorted(payload.modules),
        lead_pentester_id=user.id,
        owner_developer_id=developer.id,
        approver_id=approver.id,
        scope_policy=policy,
        scope_digest=digest,
        created_at=now,
        expires_at=expires,
    )

    db.add(eng)
    db.flush()

    approval = ScopeApproval(
        engagement_id=eng.id,
        requested_by_id=user.id,
        approver_id=approver.id,
        scope_digest=digest,
        requested_at=now,
    )

    db.add(approval)
    db.flush()

    record_scope_event(
        db,
        actor=user,
        event_type="engagement.created",
        engagement_id=eng.id,
        scope_digest=digest,
        policy=policy,
        approval_id=approval.id,
    )

    db.commit()

    return envelope(serialize_engagement(db, eng))


@router.get("/engagements")
def list_engagements(
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    user = auth[1]

    rows = db.scalars(accessible(
        select(Engagement), user
    )).all()

    return envelope([
        serialize_engagement(db, row)
        for row in rows
    ])


@router.get("/engagements/{engagement_id}")
def get_engagement(
    engagement_id: str,
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    query = select(Engagement).where(
        Engagement.id == engagement_id
    )

    row = db.scalar(accessible(query, auth[1]))

    if row is None:
        raise HTTPException(404, "Engagement not found.")

    return envelope(serialize_engagement(db, row))


@router.get("/approvals")
def list_approvals(
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    user = auth[1]

    query = select(ScopeApproval, Engagement).join(
        Engagement,
        Engagement.id == ScopeApproval.engagement_id,
    )

    query = query.where(
        ScopeApproval.scope_digest == Engagement.scope_digest,
        ScopeApproval.status != "invalidated",
    )

    if user.role != "administrator":
        query = query.where(or_(
            ScopeApproval.requested_by_id == user.id,
            ScopeApproval.approver_id == user.id,
        ))

    records = []

    for approval, eng in db.execute(query).all():
        records.append({
            "id": approval.id,
            "engagementId": eng.id,
            "engagementName": eng.name,
            "type": "scope_authorization",
            "requestedBy": db.get(
                User, approval.requested_by_id
            ).name,
            "requestedAt": iso_time(approval.requested_at),
            "approverName": db.get(
                User, approval.approver_id
            ).name,
            "status": approval.status,
            "riskLevel": "medium",
            "summary": "Review requested lab assessment scope.",
            "scopeDigest": approval.scope_digest,
            "expiresAt": iso_time(eng.expires_at),
            "decisionNote": approval.decision_note,
            "sourceSnapshot": eng.scope_policy.get(
                "sourceSnapshot"
            ),
        })

    return envelope(records)


@router.post("/approvals/{approval_id}/decision")
def decide_scope(
    approval_id: str,
    payload: ScopeDecisionRequest,
    db: Session = Depends(get_db),
    user=Depends(require_roles("approver")),
):
    approval = db.get(ScopeApproval, approval_id)

    if approval is None or approval.approver_id != user.id:
        raise HTTPException(404, "Approval not found.")

    eng = db.get(Engagement, approval.engagement_id)

    if eng is None:
        raise HTTPException(409, "Engagement unavailable.")

    if (
        eng.approver_id != user.id
        or approval.requested_by_id == user.id
        or eng.lead_pentester_id == user.id
    ):
        raise HTTPException(403, "Independent approval required.")

    now = int(time.time())

    if eng.expires_at <= now:
        raise HTTPException(409, "Authorization has expired.")

    if (
        payload.expectedScopeDigest != eng.scope_digest
        or approval.scope_digest != eng.scope_digest
    ):
        raise HTTPException(409, "Scope has changed.")

    current = current_scope_approval(db, eng)

    if (
        current is None
        or current.id != approval.id
        or current.status != "pending"
        or eng.status != "awaiting_approval"
    ):
        raise HTTPException(409, "Approval is no longer pending.")

    if (
        payload.decision == "approved"
        and "sourceSnapshot" in eng.scope_policy
    ):
        binding = eng.scope_policy["sourceSnapshot"]
        snapshot = db.get(SourceSnapshot, binding["id"])

        try:
            verified = verify_registered_snapshot(snapshot)

            if verified != binding:
                raise SnapshotBindingError(
                    "Scope snapshot identity mismatch."
                )

        except SnapshotBindingError:
            raise HTTPException(
                409,
                "Registered snapshot integrity verification failed.",
            )

        now = int(time.time())

        if eng.expires_at <= now:
            raise HTTPException(
                409,
                "Authorization has expired.",
            )

    next_status = (
        "active"
        if payload.decision == "approved"
        else "awaiting_approval"
    )

    changed = db.execute(
        update(Engagement)
        .where(
            Engagement.id == eng.id,
            Engagement.scope_digest == payload.expectedScopeDigest,
            Engagement.approver_id == user.id,
            Engagement.status == "awaiting_approval",
            Engagement.expires_at > now,
        )
        .values(status=next_status)
        .execution_options(synchronize_session=False)
    )

    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Engagement state changed.")

    decided = db.execute(
        update(ScopeApproval)
        .where(
            ScopeApproval.id == approval.id,
            ScopeApproval.status == "pending",
            ScopeApproval.approver_id == user.id,
            ScopeApproval.scope_digest == payload.expectedScopeDigest,
        )
        .values(
            status=payload.decision,
            decided_at=now,
            decision_note=payload.decisionNote,
        )
        .execution_options(synchronize_session=False)
    )

    if decided.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Approval state changed.")

    record_scope_event(
        db,
        actor=user,
        event_type=f"scope.{payload.decision}",
        engagement_id=eng.id,
        scope_digest=eng.scope_digest,
        policy=eng.scope_policy,
        approval_id=approval.id,
    )

    db.commit()
    db.expire_all()

    return envelope({
        "approvalId": approval.id,
        "status": approval.status,
        "scopeDigest": approval.scope_digest,
        "engagement": serialize_engagement(db, eng),
    })


@router.patch("/engagements/{engagement_id}/scope")
def revise_scope(
    engagement_id: str,
    payload: ScopeRevisionRequest,
    db: Session = Depends(get_db),
    user=Depends(require_roles("pentester")),
):
    eng = db.get(Engagement, engagement_id)

    if eng is None or eng.lead_pentester_id != user.id:
        raise HTTPException(404, "Engagement not found.")

    if payload.expectedScopeDigest != eng.scope_digest:
        raise HTTPException(409, "Scope has already changed.")

    if eng.status not in ("active", "awaiting_approval"):
        raise HTTPException(409, "Engagement cannot be revised.")

    approval = current_scope_approval(db, eng)

    if approval is None:
        raise HTTPException(409, "Current scope integrity check failed.")

    if "web" in eng.modules and not payload.allowedOrigins:
        raise HTTPException(422, "A web lab origin is required.")

    now = int(time.time())

    expires = int(datetime.combine(
        payload.expiresAt,
        day_time(23, 59, 59),
        tzinfo=timezone.utc,
    ).timestamp())

    if expires <= now:
        raise HTTPException(422, "Authorization has expired.")

    old_digest = eng.scope_digest
    policy = dict(eng.scope_policy)

    revision = policy.get("scopeRevision", 1)

    if type(revision) is not int or revision < 1:
        raise HTTPException(409, "Invalid scope revision.")

    policy["scopeRevision"] = revision + 1
    policy["allowedOrigins"] = payload.allowedOrigins
    policy["approvalReference"] = payload.approvalReference
    policy["expiresAt"] = iso_time(expires)

    if "sourceSnapshotId" in payload.model_fields_set:
        if payload.sourceSnapshotId is None:
            policy.pop("sourceSnapshot", None)

        else:
            if "web" not in eng.modules:
                raise HTTPException(
                    422,
                    "Web assessment module is required.",
                )

            snapshot = db.get(
                SourceSnapshot,
                str(payload.sourceSnapshotId),
            )

            if (
                snapshot is None
                or snapshot.engagement_id != eng.id
            ):
                raise HTTPException(
                    404,
                    "Source snapshot not found.",
                )

            try:
                policy["sourceSnapshot"] = (
                    verify_registered_snapshot(snapshot)
                )

            except SnapshotBindingError:
                raise HTTPException(
                    409,
                    "Registered snapshot integrity verification failed.",
                )

    if expires <= int(time.time()):
        raise HTTPException(
            422,
            "Authorization has expired.",
        )

    new_digest = digest_scope(policy)

    changed = db.execute(
        update(Engagement)
        .where(
            Engagement.id == eng.id,
            Engagement.lead_pentester_id == user.id,
            Engagement.scope_digest == old_digest,
            Engagement.status.in_(["active", "awaiting_approval"]),
        )
        .values(
            scope_policy=policy,
            scope_digest=new_digest,
            expires_at=expires,
            status="awaiting_approval",
        )
        .execution_options(synchronize_session=False)
    )

    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, "Engagement state changed.")

    db.refresh(approval)
    previous_approval_status = approval.status

    db.execute(
        update(ScopeApproval)
        .where(
            ScopeApproval.engagement_id == eng.id,
            ScopeApproval.status.in_(["pending", "approved"]),
        )
        .values(status="invalidated")
        .execution_options(synchronize_session=False)
    )

    new_approval = ScopeApproval(
        engagement_id=eng.id,
        requested_by_id=user.id,
        approver_id=eng.approver_id,
        scope_digest=new_digest,
        requested_at=now,
        status="pending",
    )

    db.add(new_approval)
    db.flush()

    record_scope_event(
        db,
        actor=user,
        event_type="scope.revised",
        engagement_id=eng.id,
        scope_digest=new_digest,
        policy=policy,
        approval_id=new_approval.id,
        previous_scope_digest=old_digest,
        previous_approval_id=approval.id,
        previous_approval_status=previous_approval_status,
    )

    block_superseded_queued_jobs(
        db,
        engagement_id=eng.id,
        new_scope_digest=new_digest,
        actor=user,
        now=int(time.time()),
    )

    db.commit()
    db.expire_all()

    return envelope(serialize_engagement(db, eng))
