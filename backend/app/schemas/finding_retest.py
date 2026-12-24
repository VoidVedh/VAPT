from typing import Literal
from uuid import UUID

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class FindingRetestRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    expectedReviewRevision: int = Field(
        strict=True,
        ge=1,
    )

    remediationId: UUID

    expectedRetestRevision: int = Field(
        strict=True,
        ge=0,
    )

    retestJobId: UUID

    decision: Literal[
        "remediation_verified",
        "still_present",
        "inconclusive",
    ]

    note: str = Field(
        min_length=10,
        max_length=4000,
    )

    @field_validator("note")
    @classmethod
    def validate_note(cls, value):
        if "\x00" in value:
            raise ValueError("Invalid retest note.")

        return value
