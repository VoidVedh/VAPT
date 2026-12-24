from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    JSON,
    String,
    Text,
    UniqueConstraint,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class FindingRetest(Base):
    __tablename__ = "finding_retests"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    remediation_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("finding_remediations.id"),
        nullable=False,
    )

    retest_job_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("assessment_jobs.id"),
        nullable=False,
    )

    reviewer_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
    )

    revision: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    decision: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    verification_method: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    original_manifest_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    retest_manifest_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    proof: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
    )

    note: Mapped[str] = mapped_column(
        Text,
        nullable=False,
    )

    created_at: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    __table_args__ = (
        UniqueConstraint(
            "remediation_id",
            "revision",
            name="uq_retest_remediation_revision",
        ),

        CheckConstraint(
            "revision >= 1",
            name="ck_retest_revision",
        ),

        CheckConstraint(
            "created_at > 0",
            name="ck_retest_time",
        ),

        CheckConstraint(
            "length(original_manifest_sha256) = 64 "
            "AND length(retest_manifest_sha256) = 64",
            name="ck_retest_manifest_hashes",
        ),

        CheckConstraint(
            "length(trim(note)) BETWEEN 10 AND 4000",
            name="ck_retest_note",
        ),

        CheckConstraint(
            """
            (
                decision = 'remediation_verified'
                AND verification_method =
                    'npm_declared_dependency_removed'
            )
            OR
            (
                decision = 'still_present'
                AND verification_method =
                    'matching_candidate_present'
            )
            OR
            (
                decision = 'inconclusive'
                AND verification_method =
                    'coverage_inconclusive'
            )
            """,
            name="ck_retest_decision_contract",
        ),
    )
