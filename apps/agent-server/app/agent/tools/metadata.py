from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ToolMetadata(BaseModel):
    name: str
    capabilityId: str
    providerId: str
    action: str
    risks: list[str] = Field(min_length=1)
    execution: Literal["server", "mcp", "client"]
    schemaKnownAtStartup: bool = True
