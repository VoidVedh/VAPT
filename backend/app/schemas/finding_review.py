from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    model_validator,
)


class FindingReviewRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    expectedRevision: int = Field(
        strict=True,
        ge=0,
    )

    decision: Literal[
        "confirmed",
        "false_positive",
        "reopened",
    ]

    severity: Literal[
        "critical",
        "high",
        "medium",
        "low",
        "info",
    ] | None = None

    note: str = Field(
        min_length=10,
        max_length=4000,
    )

    @model_validator(mode="after")
    def validate_decision(self):
        if self.decision == "confirmed":
            if self.severity is None:
                raise ValueError(
                    "Confirmed findings require a severity."
                )

        elif self.severity is not None:
            raise ValueError(
                "Severity is permitted only for confirmed findings."
            )

        if "\x00" in self.note:
            raise ValueError(
                "Invalid review note."
            )

        return self
