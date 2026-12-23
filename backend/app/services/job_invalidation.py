from sqlalchemy import select, update

from app.models.assessment_job import AssessmentJob
from app.models.audit_event import AuditEvent


def block_superseded_queued_jobs(
    db,
    *,
    engagement_id,
    new_scope_digest,
    actor,
    now,
):
    candidates = db.execute(
        select(
            AssessmentJob.id,
            AssessmentJob.scope_digest,
            AssessmentJob.snapshot_id,
            AssessmentJob.approval_id,
        )
        .where(
            AssessmentJob.engagement_id == engagement_id,
            AssessmentJob.status == "queued",
            AssessmentJob.scope_digest != new_scope_digest,
        )
    ).all()

    blocked = 0

    for job in candidates:
        changed = db.execute(
            update(AssessmentJob)
            .where(
                AssessmentJob.id == job.id,
                AssessmentJob.engagement_id == engagement_id,
                AssessmentJob.scope_digest == job.scope_digest,
                AssessmentJob.status == "queued",
            )
            .values(
                status="blocked",
                finished_at=now,
                failure_code="SCOPE_CHANGED",
            )
            .execution_options(
                synchronize_session=False
            )
        )

        if changed.rowcount != 1:
            continue

        db.add(
            AuditEvent(
                event_type="assessment_job.blocked",
                actor_id=actor.id,
                actor_role=actor.role,
                engagement_id=engagement_id,
                scope_digest=job.scope_digest,
                created_at=now,
                details={
                    "jobId": job.id,
                    "snapshotId": job.snapshot_id,
                    "approvalId": job.approval_id,
                    "previousStatus": "queued",
                    "status": "blocked",
                    "reason": "SCOPE_CHANGED",
                    "supersedingScopeDigest": new_scope_digest,
                },
            )
        )

        blocked += 1

    return blocked
