from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue


class MediaDeliveryFailure(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Literal["unsupported_media", "invalid_media", "provider_limit"]
    media_index: int = Field(ge=0)
    safe_message: str = Field(min_length=1)


class MediaDeliveryArtifactV1(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["media-delivery"]
    version: Literal[1]
    phase: Literal["tool_media_delivery"]
    original_content: list[JsonValue]
    original_artifact: JsonValue
    failures: list[MediaDeliveryFailure] = Field(min_length=1)
