from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class CreateAssessmentJobRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    snapshotId: UUID

    expectedScopeDigest: str = Field(
        pattern=r"^[a-f0-9]{64}$"
    )

    mode: Literal["web_source"]
