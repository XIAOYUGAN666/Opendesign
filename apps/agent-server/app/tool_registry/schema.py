from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field, HttpUrl


RiskLevel = Literal["read", "write", "execute", "export", "external_effect", "destructive"]
ProviderKind = Literal["mcp", "native", "frontend"]
ProviderStatus = Literal["installed", "starting", "running", "stopped", "error"]
DecisionType = Literal["approve", "reject", "edit", "respond"]


class InterruptPolicy(BaseModel):
    required: bool
    allowedDecisions: list[DecisionType] = Field(default_factory=list)
    description: str = ""


class ToolProviderSnapshot(BaseModel):
    id: str
    name: str = ""
    kind: ProviderKind
    status: ProviderStatus
    endpoint: HttpUrl | None = None
    version: str | None = None
    description: str = ""
    error: str | None = None


class ToolSnapshot(BaseModel):
    name: str
    displayName: str = ""
    provider: str
    kind: ProviderKind
    category: str = ""
    risk: RiskLevel
    enabled: bool
    description: str = ""
    source: str = ""
    interrupt: InterruptPolicy


class ToolRegistrySnapshot(BaseModel):
    revision: int
    updatedAt: str
    providers: list[ToolProviderSnapshot]
    tools: list[ToolSnapshot]

    def enabled_mcp_providers(self) -> list[ToolProviderSnapshot]:
        return [
            provider
            for provider in self.providers
            if provider.kind == "mcp" and provider.status == "running" and provider.endpoint is not None
        ]

    def enabled_tools(self) -> list[ToolSnapshot]:
        return [tool for tool in self.tools if tool.enabled]

    def enabled_mcp_tool_names(self) -> set[str]:
        running_mcp_provider_ids = {provider.id for provider in self.enabled_mcp_providers()}
        return {
            tool.name
            for tool in self.tools
            if tool.kind == "mcp"
            and tool.enabled
            and tool.provider in running_mcp_provider_ids
        }
