from uuid import uuid4

from sqlalchemy import Index as SAIndex, text as sql_text
from sqlalchemy import (
    BigInteger,
    String,
    ForeignKey,
    ForeignKeyConstraint,
    CheckConstraint,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class AssessmentJob(Base):
    __tablename__ = "assessment_jobs"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    engagement_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("engagements.id"),
        nullable=False,
        index=True,
    )

    snapshot_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False,
        index=True,
    )

    approval_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("scope_approvals.id"),
        nullable=False,
    )

    requested_by_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
    )

    scope_digest: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    mode: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="web_source",
    )

    status: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="queued",
        index=True,
    )

    created_at: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    started_at: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    finished_at: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    failure_code: Mapped[str | None] = mapped_column(
        String(80),
        nullable=True,
    )

    evidence_manifest_sha256: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    evidence_artifact_count: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    coverage_status: Mapped[str | None] = mapped_column(
        String(24),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            "(status = 'completed' "
            "AND evidence_manifest_sha256 IS NOT NULL "
            "AND length(evidence_manifest_sha256) = 64 "
            "AND evidence_artifact_count IS NOT NULL "
            "AND evidence_artifact_count > 0 "
            "AND coverage_status IS NOT NULL "
            "AND coverage_status IN ('partial', 'review_required')) "
            "OR (status <> 'completed' "
            "AND evidence_manifest_sha256 IS NULL "
            "AND evidence_artifact_count IS NULL "
            "AND coverage_status IS NULL)",
            name="ck_job_completion_evidence",
        ),

        ForeignKeyConstraint(
            ["snapshot_id", "engagement_id"],
            ["source_snapshots.id",
             "source_snapshots.engagement_id"],
            name="fk_job_snapshot_engagement",
        ),

        CheckConstraint(
            "length(scope_digest) = 64",
            name="ck_job_scope_digest",
        ),

        CheckConstraint(
            "mode = 'web_source'",
            name="ck_job_supported_mode",
        ),

        CheckConstraint(
            "status IN ('queued', 'running', 'completed', "
            "'failed', 'cancelled', 'blocked')",
            name="ck_job_status",
        ),
    )

    worker_id: Mapped[str | None] = mapped_column(
        String(36),
        nullable=True,
    )

    claim_token_sha256: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )

    heartbeat_at: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    lease_expires_at: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

# Prevent multiple active jobs for a single engagement.
SAIndex(
    "uq_assessment_jobs_active_engagement",
    AssessmentJob.__table__.c.engagement_id,
    unique=True,
    sqlite_where=sql_text(
        "status IN ('queued', 'running')"
    ),
    postgresql_where=sql_text(
        "status IN ('queued', 'running')"
    ),
)
