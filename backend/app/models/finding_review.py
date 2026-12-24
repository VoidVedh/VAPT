from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class FindingReview(Base):
    __tablename__ = "finding_reviews"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    candidate_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("finding_candidates.id"),
        nullable=False,
    )

    revision: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    reviewer_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
    )

    decision: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
    )

    validated_severity: Mapped[str | None] = mapped_column(
        String(16),
        nullable=True,
    )

    assigned_developer_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=True,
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
            "candidate_id",
            "revision",
            name="uq_finding_review_revision",
        ),

        CheckConstraint(
            "revision >= 1",
            name="ck_finding_review_revision",
        ),

        CheckConstraint(
            "created_at > 0",
            name="ck_finding_review_time",
        ),

        CheckConstraint(
            "length(trim(note)) BETWEEN 10 AND 4000",
            name="ck_finding_review_note",
        ),

        CheckConstraint(
            "decision != 'reopened' OR revision > 1",
            name="ck_finding_review_reopen_revision",
        ),

        CheckConstraint(
            """
            (
                decision = 'confirmed'
                AND validated_severity IS NOT NULL
                AND validated_severity IN (
                    'critical', 'high', 'medium',
                    'low', 'info'
                )
                AND assigned_developer_id IS NOT NULL
                AND assigned_developer_id != reviewer_id
            )
            OR
            (
                decision IN ('false_positive', 'reopened')
                AND validated_severity IS NULL
                AND assigned_developer_id IS NULL
            )
            """,
            name="ck_finding_review_decision_contract",
        ),
    )
