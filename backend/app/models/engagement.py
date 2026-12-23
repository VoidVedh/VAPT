from uuid import uuid4

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    ForeignKey,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class Engagement(Base):
    __tablename__ = "engagements"

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    name: Mapped[str] = mapped_column(String(150))
    application: Mapped[str] = mapped_column(String(150))
    organization: Mapped[str] = mapped_column(String(150))
    stack: Mapped[str] = mapped_column(String(200))

    environment: Mapped[str] = mapped_column(String(30))
    modules: Mapped[list] = mapped_column(JSON)

    lead_pentester_id: Mapped[str] = mapped_column(
        ForeignKey("users.id")
    )

    owner_developer_id: Mapped[str] = mapped_column(
        ForeignKey("users.id")
    )

    approver_id: Mapped[str] = mapped_column(
        ForeignKey("users.id")
    )

    status: Mapped[str] = mapped_column(
        String(30),
        default="awaiting_approval",
    )

    scope_policy: Mapped[dict] = mapped_column(JSON)

    scope_digest: Mapped[str] = mapped_column(String(64))

    created_at: Mapped[int] = mapped_column(BigInteger)

    expires_at: Mapped[int] = mapped_column(BigInteger)


class ScopeApproval(Base):
    __tablename__ = "scope_approvals"

    __table_args__ = (
        CheckConstraint(
            "requested_by_id <> approver_id",
            name="independent_scope_approval",
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected', 'invalidated')",
            name="valid_approval_status",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    engagement_id: Mapped[str] = mapped_column(
        ForeignKey("engagements.id"),
        index=True,
    )

    requested_by_id: Mapped[str] = mapped_column(
        ForeignKey("users.id")
    )

    approver_id: Mapped[str] = mapped_column(
        ForeignKey("users.id")
    )

    scope_digest: Mapped[str] = mapped_column(String(64))

    status: Mapped[str] = mapped_column(
        String(20),
        default="pending",
    )

    requested_at: Mapped[int] = mapped_column(BigInteger)

    decided_at: Mapped[int | None] = mapped_column(
        BigInteger,
        nullable=True,
    )

    decision_note: Mapped[str] = mapped_column(
        Text,
        default="",
    )
