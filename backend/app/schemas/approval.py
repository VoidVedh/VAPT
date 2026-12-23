from uuid import UUID

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class ScopeDecisionRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    decision: Literal["approved", "rejected"]

    expectedScopeDigest: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    decisionNote: str = Field(
        min_length=10,
        max_length=1000,
    )


from datetime import date
from pydantic import field_validator

from app.schemas.engagement import normalize_origins


class ScopeRevisionRequest(BaseModel):
    sourceSnapshotId: UUID | None = None

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    expectedScopeDigest: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    approvalReference: str = Field(
        min_length=3,
        max_length=200,
    )

    expiresAt: date

    allowedOrigins: list[str] = Field(
        max_length=20,
    )

    @field_validator("allowedOrigins")
    @classmethod
    def validate_origins(cls, values):
        for value in values:
            if not value.strip() or "\n" in value or "\r" in value:
                raise ValueError("Invalid origin.")

        return normalize_origins("\n".join(values))
