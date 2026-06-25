from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class ProviderRuntime(BaseModel):
    providerId: str
    status: Literal["running", "stopped", "error", "unknown"]
    endpoint: str | None = None
    sessionMode: Literal["stateful", "stateless"] | None = None
    message: str | None = None


class ToolRuntime(BaseModel):
    toolName: str
    capabilityId: str
    providerId: str
    action: str
    risks: list[str] = Field(min_length=1)
    enabled: bool
    execution: Literal["server", "mcp", "client"]
    ui: dict[str, object] = Field(default_factory=dict)


class ToolRuntimeState(BaseModel):
    version: int = 1
    revision: int = 1
    providers: list[ProviderRuntime]
    tools: list[ToolRuntime]

    def running_provider_ids(self) -> set[str]:
        return {
            provider.providerId
            for provider in self.providers
            if provider.status == "running"
        }
