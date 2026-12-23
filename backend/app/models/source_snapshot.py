from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    String,
    ForeignKey,
    CheckConstraint,
    UniqueConstraint,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class SourceSnapshot(Base):
    __tablename__ = "source_snapshots"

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

    created_by_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id"),
        nullable=False,
    )

    git_commit: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    archive_sha256: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    archive_size_bytes: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    created_at: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "length(git_commit) IN (40, 64)",
            name="ck_snapshot_commit_length",
        ),

        CheckConstraint(
            "length(archive_sha256) = 64",
            name="ck_snapshot_archive_hash",
        ),

        CheckConstraint(
            "archive_size_bytes > 0",
            name="ck_snapshot_archive_size",
        ),

        UniqueConstraint(
            "id",
            "engagement_id",
            name="uq_snapshot_engagement",
        ),
    )
