from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)


class RemediationSubmissionRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    expectedReviewRevision: int = Field(
        strict=True,
        ge=1,
    )

    expectedRemediationRevision: int = Field(
        strict=True,
        ge=0,
    )

    proposedGitCommit: str = Field(
        pattern=r"^(?:[a-f0-9]{40}|[a-f0-9]{64})$",
    )

    note: str = Field(
        min_length=10,
        max_length=4000,
    )

    @field_validator("note")
    @classmethod
    def validate_note(cls, value):
        if "\x00" in value:
            raise ValueError("Invalid remediation note.")

        return value
