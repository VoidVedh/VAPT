from uuid import uuid4

from sqlalchemy import CheckConstraint, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database.session import Base


class User(Base):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "role IN ('administrator', 'pentester', "
            "'developer', 'approver', 'management')",
            name="valid_user_role",
        ),
        CheckConstraint(
            "status IN ('active', 'invited', 'disabled')",
            name="valid_user_status",
        ),
    )

    id: Mapped[str] = mapped_column(
        String(36),
        primary_key=True,
        default=lambda: str(uuid4()),
    )

    name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(254), unique=True)
    password_hash: Mapped[str] = mapped_column(String(512))
    role: Mapped[str] = mapped_column(String(30))
    team: Mapped[str] = mapped_column(String(100), default="")
    status: Mapped[str] = mapped_column(
        String(20),
        default="active",
    )
