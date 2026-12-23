import re

from datetime import date, datetime, timezone
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


def normalize_origins(text: str) -> list[str]:
    origins = set()

    for value in text.splitlines():
        value = value.strip()

        if not value:
            continue

        match = re.fullmatch(
            r"(https?)://(localhost|127\.0\.0\.1)(?::([0-9]{1,5}))?",
            value,
            flags=re.IGNORECASE,
        )

        if not match:
            raise ValueError(
                "Only local lab origins are supported."
            )

        scheme, host, port = match.groups()

        scheme = scheme.lower()
        host = host.lower()

        if port is not None:
            number = int(port)

            if not 1 <= number <= 65535:
                raise ValueError("Invalid port.")

            default = 80 if scheme == "http" else 443
            suffix = "" if number == default else f":{number}"
        else:
            suffix = ""

        origins.add(f"{scheme}://{host}{suffix}")

    return sorted(origins)


class CreateEngagementRequest(BaseModel):
    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
    )

    name: str = Field(min_length=4, max_length=150)
    application: str = Field(min_length=3, max_length=150)
    organization: str = Field(min_length=2, max_length=150)
    stack: str = Field(min_length=3, max_length=200)

    environment: Literal["lab"]

    modules: list[Literal["web", "android"]] = Field(
        min_length=1,
        max_length=2,
    )

    allowedOriginsText: str = Field(
        default="",
        max_length=2048,
    )

    androidPackageId: str = Field(
        default="",
        max_length=200,
    )

    approvalReference: str = Field(
        min_length=4,
        max_length=150,
    )

    expiresAt: date

    leadPentester: UUID
    ownerDeveloper: UUID
    approver: UUID

    allowCrossOriginRedirects: Literal[False] = False

    @model_validator(mode="after")
    def validate_scope(self):
        if len(set(self.modules)) != len(self.modules):
            raise ValueError("Duplicate modules are not allowed.")

        today = datetime.now(timezone.utc).date()

        if self.expiresAt < today:
            raise ValueError("Authorization has expired.")

        if len({
            self.leadPentester,
            self.ownerDeveloper,
            self.approver,
        }) != 3:
            raise ValueError("Separate team identities are required.")

        origins = normalize_origins(self.allowedOriginsText)

        if "web" in self.modules and not origins:
            raise ValueError("A web lab origin is required.")

        if "android" in self.modules:
            if not re.fullmatch(
                r"[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+",
                self.androidPackageId,
            ):
                raise ValueError("Invalid Android package ID.")

        return self
