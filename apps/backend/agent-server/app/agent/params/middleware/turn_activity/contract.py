from __future__ import annotations

from datetime import datetime, timezone
import re
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator, model_validator


MAX_SAFE_INTEGER = 9_007_199_254_740_991
_UTC_TIMESTAMP = re.compile(
    r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d{3})?Z$"
)


def _valid_id(value: str) -> str:
    if not value or len(value) > 512 or any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise ValueError("identifier must contain 1-512 non-control code points")
    return value


def _valid_timestamp(value: str) -> str:
    if not _UTC_TIMESTAMP.fullmatch(value):
        raise ValueError("timestamp must be RFC 3339 UTC ending in Z")
    try:
        datetime.fromisoformat(value[:-1] + "+00:00")
    except ValueError as exc:
        raise ValueError("timestamp is not a valid calendar instant") from exc
    return value


def _format_utc(value: datetime) -> str:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("datetime must be timezone-aware")
    utc = value.astimezone(timezone.utc)
    milliseconds = utc.microsecond // 1000
    return utc.replace(microsecond=milliseconds * 1000).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class TurnActivityStateV1(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, populate_by_name=True)

    schema_version: Literal[1] = Field(default=1, alias="schemaVersion")
    activity_id: str = Field(alias="activityId")
    initial_run_id: str = Field(alias="initialRunId")
    user_message_id: str = Field(alias="userMessageId")
    assistant_message_id: str | None = Field(default=None, alias="assistantMessageId")
    boundary_parent_message_id: str | None = Field(default=None, alias="boundaryParentMessageId")
    status: Literal["running", "completed"]
    started_at: str = Field(alias="startedAt")
    has_tool_activity: bool = Field(default=False, alias="hasToolActivity")
    completed_at: str | None = Field(default=None, alias="completedAt")
    elapsed_ms: StrictInt | None = Field(default=None, alias="elapsedMs")
    elapsed_kind: Literal["graph_wall_clock"] = Field(default="graph_wall_clock", alias="elapsedKind")
    includes_approval_wait: Literal[True] = Field(default=True, alias="includesApprovalWait")

    _validate_activity_id = field_validator("activity_id")(_valid_id)
    _validate_initial_run_id = field_validator("initial_run_id")(_valid_id)
    _validate_user_message_id = field_validator("user_message_id")(_valid_id)

    @field_validator("assistant_message_id", "boundary_parent_message_id")
    @classmethod
    def _validate_optional_id(cls, value: str | None) -> str | None:
        return None if value is None else _valid_id(value)

    @field_validator("started_at", "completed_at")
    @classmethod
    def _validate_time(cls, value: str | None) -> str | None:
        return None if value is None else _valid_timestamp(value)

    @field_validator("elapsed_ms")
    @classmethod
    def _validate_elapsed(cls, value: int | None) -> int | None:
        if value is not None and (type(value) is not int or value < 0 or value > MAX_SAFE_INTEGER):
            raise ValueError("elapsedMs must be a non-negative JavaScript-safe integer")
        return value

    @model_validator(mode="after")
    def _validate_status_fields(self) -> Self:
        if self.status == "running" and (self.completed_at is not None or self.elapsed_ms is not None):
            raise ValueError("running activity cannot contain completion fields")
        if self.status == "completed" and (self.completed_at is None or self.elapsed_ms is None):
            raise ValueError("completed activity requires both completion fields")
        return self

    def storage_value(self) -> dict[str, object]:
        return self.model_dump(by_alias=True, mode="json", exclude_none=True)


class TurnActivityBoundaryV1(TurnActivityStateV1):
    @model_validator(mode="after")
    def _validate_boundary(self) -> Self:
        if self.status != "completed" or not self.has_tool_activity:
            raise ValueError("boundary requires completed tool activity")
        if self.assistant_message_id is None or self.boundary_parent_message_id is None:
            raise ValueError("boundary requires assistant message identities")
        return self


def new_running_activity(*, activity_id: str, initial_run_id: str, user_message_id: str, now: datetime) -> TurnActivityStateV1:
    return TurnActivityStateV1(
        activityId=activity_id,
        initialRunId=initial_run_id,
        userMessageId=user_message_id,
        status="running",
        startedAt=_format_utc(now),
    )


def record_tool_activity(activity: TurnActivityStateV1, *, assistant_message_id: str, boundary_parent_message_id: str) -> TurnActivityStateV1:
    first_id = activity.assistant_message_id or assistant_message_id
    return activity.model_copy(
        update={
            "assistant_message_id": _valid_id(first_id),
            "boundary_parent_message_id": _valid_id(boundary_parent_message_id),
            "has_tool_activity": True,
        }
    )


def complete_activity(activity: TurnActivityStateV1, *, now: datetime) -> TurnActivityStateV1:
    completed_at = _format_utc(now)
    start = datetime.fromisoformat(activity.started_at[:-1] + "+00:00")
    end = datetime.fromisoformat(completed_at[:-1] + "+00:00")
    elapsed_ms = max(0, int((end - start).total_seconds() * 1000))
    return TurnActivityStateV1.model_validate(
        {
            **activity.storage_value(),
            "status": "completed",
            "completedAt": completed_at,
            "elapsedMs": min(elapsed_ms, MAX_SAFE_INTEGER),
        }
    )


def boundary_from_activity(activity: TurnActivityStateV1) -> TurnActivityBoundaryV1 | None:
    if activity.status != "completed" or not activity.has_tool_activity:
        return None
    if activity.assistant_message_id is None or activity.boundary_parent_message_id is None:
        return None
    return TurnActivityBoundaryV1.model_validate(activity.storage_value())
