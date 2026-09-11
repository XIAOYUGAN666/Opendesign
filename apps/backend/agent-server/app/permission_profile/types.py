from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

PermissionProfile = Literal["ask_user", "auto_review", "full_access"]
PermissionProfileTransitionState = Literal[
    "ready", "transitioning", "recovery_required"
]
PermissionProfileErrorCategory = Literal[
    "PERMISSION_PROFILE_BUSY",
    "SANDBOX_CLEANUP_REQUIRED",
    "PERMISSION_PROFILE_UNAVAILABLE",
]

PROFILE_NAMESPACE = ("application", "permission-profile")
PROFILE_KEY = "current"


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


class PermissionProfileTransitionSnapshot(BaseModel):
    """Safe process-local status paired with, but never persisted as, the record."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_version: Literal[1] = Field(alias="schemaVersion")
    state: PermissionProfileTransitionState
    target_profile: PermissionProfile | None = Field(alias="targetProfile")
    error_category: PermissionProfileErrorCategory | None = Field(alias="errorCategory")

    @model_validator(mode="after")
    def validate_state(self) -> PermissionProfileTransitionSnapshot:
        if self.state == "ready" and (
            self.target_profile is not None or self.error_category is not None
        ):
            raise ValueError("ready transition cannot have target or error")
        if self.state == "transitioning" and self.error_category is not None:
            raise ValueError("transitioning transition cannot have an error")
        if self.state == "recovery_required" and self.error_category is None:
            raise ValueError("recovery transition requires an error category")
        return self

    def storage_value(self) -> dict[str, object]:
        return {
            "schemaVersion": self.schema_version,
            "state": self.state,
            "targetProfile": self.target_profile,
            "errorCategory": self.error_category,
        }


class ApplicationPermissionProfileSnapshot(BaseModel):
    """Transport envelope; nested ``record`` remains the sole profile authority."""

    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    record: ApplicationPermissionProfile
    transition: PermissionProfileTransitionSnapshot

    def storage_value(self) -> dict[str, object]:
        return {
            "record": self.record.storage_value(),
            "transition": self.transition.storage_value(),
        }
