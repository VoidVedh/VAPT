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


class FindingRemediation(Base):
    __tablename__ = "finding_remediations"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    finding_review_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("finding_reviews.id"),
        nullable=False,
    )

    developer_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
    )

    revision: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    proposed_git_commit: Mapped[str] = mapped_column(
        String(64),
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
            "finding_review_id",
            "revision",
            name="uq_remediation_review_revision",
        ),

        CheckConstraint(
            "revision >= 1",
            name="ck_remediation_revision",
        ),

        CheckConstraint(
            "created_at > 0",
            name="ck_remediation_time",
        ),

        CheckConstraint(
            "length(proposed_git_commit) IN (40, 64) "
            "AND proposed_git_commit = lower(proposed_git_commit)",
            name="ck_remediation_commit",
        ),

        CheckConstraint(
            "length(trim(note)) BETWEEN 10 AND 4000",
            name="ck_remediation_note",
        ),
    )
