from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PermissionProfile = Literal["ask_user", "auto_review", "full_access"]
PROFILE_NAMESPACE = ("application", "permission-profile")
PROFILE_KEY = "current"
THREAD_PROFILE_NAMESPACE = (*PROFILE_NAMESPACE, "threads")
RUN_PERMISSION_NAMESPACE = (*PROFILE_NAMESPACE, "runs")


class ApplicationPermissionProfile(BaseModel):
    """The sole application-global permission authority record."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    profile: PermissionProfile
    revision: int = Field(gt=0, strict=True)
    schema_version: Literal[1] = Field(alias="schemaVersion")
    updated_at: datetime = Field(alias="updatedAt")

    @field_validator("updated_at")
    @classmethod
    def validate_updated_at(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("updatedAt must be a timezone-aware UTC datetime")
        return value.astimezone(UTC)

    def storage_value(self) -> dict[str, object]:
        return {
            "profile": self.profile,
            "revision": self.revision,
            "schemaVersion": self.schema_version,
            "updatedAt": self.updated_at.isoformat().replace("+00:00", "Z"),
        }


class ApplicationPermissionProfileSnapshot(BaseModel):
    """Transport envelope; nested ``record`` remains the sole profile authority."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    record: ApplicationPermissionProfile

    def storage_value(self) -> dict[str, object]:
        return {
            "record": self.record.storage_value(),
        }


class ThreadPermissionSelection(ApplicationPermissionProfile):
    """Revision zero represents inheritance from the current application default."""

    revision: int = Field(ge=0, strict=True)
