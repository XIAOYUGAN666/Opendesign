from __future__ import annotations

from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, field_validator

from app.agent.params.context_schema.types import ApprovalMode
from app.agent.params.model.types import ModelId, ReasoningEffort


class AgentRuntimeContext(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    model: ModelId | None = None
    reasoning_effort: ReasoningEffort | None = None
    web_search_enabled: bool = False
    user_time_zone: str | None = None
    approval_mode: ApprovalMode | None = None

    @field_validator("user_time_zone")
    @classmethod
    def validate_user_time_zone(cls, value: str | None) -> str | None:
        if value is None:
            return None

        try:
            ZoneInfo(value)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("user_time_zone must be a valid IANA time zone") from exc
        return value
