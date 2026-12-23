import time
import sqlite3

from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError, OperationalError

from app.api.auth import (
    envelope,
    get_auth_context,
    require_roles,
)

from app.api.engagements import accessible, iso_time
from app.database.session import get_db

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent
from app.models.engagement import Engagement

from app.schemas.assessment import CreateAssessmentJobRequest

from app.services.assessment_authorization import (
    authorized_source_context,
)

from app.services.snapshot_binding import (
    SnapshotBindingError,
    snapshot_identity,
    verify_registered_snapshot,
)


router = APIRouter(
    prefix="/api/v1",
    tags=["Assessment Jobs"],
)


def serialize_job(job):
    return {
        "id": job.id,
        "engagementId": job.engagement_id,
        "snapshotId": job.snapshot_id,
        "approvalId": job.approval_id,
        "requestedById": job.requested_by_id,
        "scopeDigest": job.scope_digest,
        "mode": job.mode,
        "status": job.status,
        "createdAt": iso_time(job.created_at),
        "startedAt": (
            iso_time(job.started_at)
            if job.started_at is not None else None
        ),
        "finishedAt": (
            iso_time(job.finished_at)
            if job.finished_at is not None else None
        ),
        "failureCode": job.failure_code,
    }


@router.post(
    "/engagements/{engagement_id}/assessment-jobs",
    status_code=201,
)
def create_assessment_job(
    engagement_id: UUID,
    payload: CreateAssessmentJobRequest,
    db: Session = Depends(get_db),
    user=Depends(require_roles("pentester")),
):
    try:
        return queue_assessment_job(
            engagement_id,
            payload,
            db,
            user,
        )

    except IntegrityError as error:
        db.rollback()

        original = error.orig

        sqlite_conflict = (
            getattr(original, "sqlite_errorname", None)
            == "SQLITE_CONSTRAINT_UNIQUE"
            and str(original)
            == "UNIQUE constraint failed: assessment_jobs.engagement_id"
        )

        postgres_conflict = (
            getattr(
                getattr(original, "diag", None),
                "constraint_name",
                None,
            ) == "uq_assessment_jobs_active_engagement"
        )

        if sqlite_conflict or postgres_conflict:
            raise HTTPException(
                409,
                "An active assessment job already exists.",
            ) from None

        raise

    except OperationalError as error:
        db.rollback()

        sqlite_code = getattr(
            error.orig,
            "sqlite_errorcode",
            None,
        )

        if (
            isinstance(sqlite_code, int)
            and (sqlite_code & 0xFF) in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            )
        ):
            raise HTTPException(
                status_code=503,
                detail="Assessment queue is busy. Retry shortly.",
                headers={"Retry-After": "1"},
            ) from None

        raise

    except Exception:
        db.rollback()
        raise


def queue_assessment_job(
    engagement_id,
    payload,
    db,
    user,
):
    engagement_id = str(engagement_id)
    snapshot_id = str(payload.snapshotId)

    engagement = db.get(Engagement, engagement_id)

    if (
        engagement is None
        or engagement.lead_pentester_id != user.id
    ):
        raise HTTPException(
            404,
            "Engagement not found.",
        )

    if engagement.scope_digest != payload.expectedScopeDigest:
        raise HTTPException(
            409,
            "Scope has changed. Refresh the engagement.",
        )

    approval, snapshot = authorized_source_context(
        db,
        engagement,
        snapshot_id,
    )

    try:
        verified_identity = verify_registered_snapshot(snapshot)

    except SnapshotBindingError:
        raise HTTPException(
            409,
            "Source snapshot integrity verification failed.",
        )

    now = int(time.time())

    locked = db.execute(
        update(Engagement)
        .where(
            Engagement.id == engagement_id,
            Engagement.lead_pentester_id == user.id,
            Engagement.scope_digest == payload.expectedScopeDigest,
            Engagement.expires_at > now,
            Engagement.status == "active",
        )
        .values(
            scope_digest=payload.expectedScopeDigest
        )
        .execution_options(synchronize_session=False)
    )

    if locked.rowcount != 1:
        db.rollback()

        raise HTTPException(
            409,
            "Assessment authorization has changed.",
        )

    db.expire_all()

    engagement = db.get(Engagement, engagement_id)

    approval, snapshot = authorized_source_context(
        db,
        engagement,
        snapshot_id,
    )

    if snapshot_identity(snapshot) != verified_identity:
        raise HTTPException(
            409,
            "Source snapshot identity has changed.",
        )

    existing_job = db.scalar(
        select(AssessmentJob.id)
        .where(
            AssessmentJob.engagement_id == engagement_id,
            AssessmentJob.status.in_(["queued", "running"]),
        )
        .limit(1)
    )

    if existing_job is not None:
        raise HTTPException(
            409,
            "An active assessment job already exists.",
        )

    now = int(time.time())

    if engagement.expires_at <= now:
        raise HTTPException(
            409,
            "Assessment authorization has expired.",
        )

    job = AssessmentJob(
        id=str(uuid4()),
        engagement_id=engagement_id,
        snapshot_id=snapshot_id,
        approval_id=approval.id,
        requested_by_id=user.id,
        scope_digest=engagement.scope_digest,
        mode=payload.mode,
        status="queued",
        created_at=now,
        started_at=None,
        finished_at=None,
        failure_code=None,
    )

    db.add(job)
    db.flush()

    db.add(
        AuditEvent(
            event_type="assessment_job.queued",
            actor_id=user.id,
            actor_role=user.role,
            engagement_id=engagement_id,
            scope_digest=engagement.scope_digest,
            created_at=now,
            details={
                "jobId": job.id,
                "approvalId": approval.id,
                "mode": job.mode,
                "status": job.status,
                "sourceSnapshot": verified_identity,
            },
        )
    )

    result = serialize_job(job)

    db.commit()

    return envelope(result)


@router.get(
    "/engagements/{engagement_id}/assessment-jobs"
)
def list_assessment_jobs(
    engagement_id: UUID,
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    engagement_id = str(engagement_id)

    engagement = db.scalar(
        accessible(
            select(Engagement).where(
                Engagement.id == engagement_id
            ),
            auth[1],
        )
    )

    if engagement is None:
        raise HTTPException(
            404,
            "Engagement not found.",
        )

    rows = db.scalars(
        select(AssessmentJob)
        .where(
            AssessmentJob.engagement_id == engagement_id
        )
        .order_by(
            AssessmentJob.created_at.desc(),
            AssessmentJob.id.desc(),
        )
        .offset(offset)
        .limit(limit)
    ).all()

    return envelope([
        serialize_job(row)
        for row in rows
    ])


@router.get(
    "/engagements/{engagement_id}/assessment-jobs/{job_id}"
)
def get_assessment_job(
    engagement_id: UUID,
    job_id: UUID,
    db: Session = Depends(get_db),
    auth=Depends(get_auth_context),
):
    engagement_id = str(engagement_id)

    engagement = db.scalar(
        accessible(
            select(Engagement).where(
                Engagement.id == engagement_id
            ),
            auth[1],
        )
    )

    if engagement is None:
        raise HTTPException(
            404,
            "Engagement not found.",
        )

    job = db.scalar(
        select(AssessmentJob).where(
            AssessmentJob.id == str(job_id),
            AssessmentJob.engagement_id == engagement_id,
        )
    )

    if job is None:
        raise HTTPException(
            404,
            "Assessment job not found.",
        )

    return envelope(serialize_job(job))


@router.post(
    "/engagements/{engagement_id}/assessment-jobs/{job_id}/cancel"
)
def cancel_assessment_job(
    engagement_id: UUID,
    job_id: UUID,
    db: Session = Depends(get_db),
    user=Depends(require_roles("pentester")),
):
    try:
        return cancel_queued_job(
            str(engagement_id),
            str(job_id),
            db,
            user,
        )

    except OperationalError as error:
        db.rollback()

        code = getattr(
            error.orig,
            "sqlite_errorcode",
            None,
        )

        if (
            isinstance(code, int)
            and (code & 0xFF) in (
                sqlite3.SQLITE_BUSY,
                sqlite3.SQLITE_LOCKED,
            )
        ):
            raise HTTPException(
                status_code=503,
                detail="Assessment queue is busy. Retry shortly.",
                headers={"Retry-After": "1"},
            ) from None

        raise

    except Exception:
        db.rollback()
        raise


def cancel_queued_job(
    engagement_id,
    job_id,
    db,
    user,
):
    engagement = db.get(
        Engagement,
        engagement_id,
    )

    if (
        engagement is None
        or engagement.lead_pentester_id != user.id
    ):
        raise HTTPException(
            404,
            "Engagement not found.",
        )

    job = db.scalar(
        select(AssessmentJob).where(
            AssessmentJob.id == job_id,
            AssessmentJob.engagement_id == engagement_id,
        )
    )

    if job is None:
        raise HTTPException(
            404,
            "Assessment job not found.",
        )

    if job.status != "queued":
        raise HTTPException(
            409,
            "Only queued assessment jobs can be cancelled.",
        )

    now = int(time.time())

    changed = db.execute(
        update(AssessmentJob)
        .where(
            AssessmentJob.id == job_id,
            AssessmentJob.engagement_id == engagement_id,
            AssessmentJob.status == "queued",
        )
        .values(
            status="cancelled",
            finished_at=now,
            failure_code=None,
        )
        .execution_options(
            synchronize_session=False
        )
    )

    if changed.rowcount != 1:
        raise HTTPException(
            409,
            "Assessment job status has changed.",
        )

    db.refresh(job)

    db.add(
        AuditEvent(
            event_type="assessment_job.cancelled",
            actor_id=user.id,
            actor_role=user.role,
            engagement_id=engagement_id,
            scope_digest=job.scope_digest,
            created_at=now,
            details={
                "jobId": job.id,
                "snapshotId": job.snapshot_id,
                "approvalId": job.approval_id,
                "previousStatus": "queued",
                "status": "cancelled",
                "reason": "requested_by_pentester",
            },
        )
    )

    result = serialize_job(job)

    db.commit()

    return envelope(result)
