from sqlalchemy import (
    BigInteger,
    Integer,
    String,
    JSON,
    CheckConstraint,
)

from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class AuditEvent(Base):
    __tablename__ = "audit_events"

    id: Mapped[int] = mapped_column(
        Integer,
        primary_key=True,
        autoincrement=True,
    )

    event_type: Mapped[str] = mapped_column(
        String(80),
        nullable=False,
        index=True,
    )

    actor_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False,
        index=True,
    )

    actor_role: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
    )

    engagement_id: Mapped[str] = mapped_column(
        String(36),
        nullable=False,
        index=True,
    )

    scope_digest: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
    )

    details: Mapped[dict] = mapped_column(
        JSON,
        nullable=False,
        default=dict,
    )

    created_at: Mapped[int] = mapped_column(
        BigInteger,
        nullable=False,
    )

    __table_args__ = (
        CheckConstraint(
            "length(scope_digest) = 64",
            name="ck_audit_scope_digest_length",
        ),
    )
