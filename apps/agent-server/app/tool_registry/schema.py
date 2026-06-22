from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, HttpUrl


RiskLevel = Literal["read", "write", "execute", "export", "external_effect", "destructive"]
ProviderKind = Literal["mcp", "native", "frontend"]
ProviderStatus = Literal["installed", "starting", "running", "stopped", "error"]
DecisionType = Literal["approve", "reject", "edit", "respond"]
ProviderSessionMode = Literal["stateless", "stateful"]
ProviderReloadPolicy = Literal["graph_rebuild", "dynamic_filter"]
ToolDomain = Literal["web", "rfem", "knowledge", "workspace", "frontend", "system"]
ToolCapability = Literal["search", "read", "create", "update", "delete", "execute", "export"]
ToolOrigin = Literal["framework", "builtin", "plugin", "manifest"]
ToolExecution = Literal["server", "mcp", "client"]


class RegistryModel(BaseModel):
    model_config = ConfigDict(populate_by_name=True)


class ProviderUi(RegistryModel):
    icon: str | None = None
    order: int | None = None
    group: str | None = None


class ToolRequirements(RegistryModel):
    env: tuple[str, ...] = ()


class ToolUi(RegistryModel):
    icon: str | None = None
    order: int | None = None
    placement: Literal["composer", "tool_menu", "mcp_menu", "hidden"] | None = None
    group: str | None = None


class InterruptPolicy(RegistryModel):
    required: bool
    allowedDecisions: list[DecisionType] = Field(default_factory=list)
    description: str = ""


class ToolProviderSnapshot(RegistryModel):
    id: str
    name: str = ""
    kind: ProviderKind
    status: ProviderStatus
    endpoint: HttpUrl | None = None
    version: str | None = None
    description: str = ""
    error: str | None = None
    session_mode: ProviderSessionMode = Field(default="stateless", alias="sessionMode")
    reload_policy: ProviderReloadPolicy = Field(default="graph_rebuild", alias="reloadPolicy")
    ui: ProviderUi = Field(default_factory=ProviderUi)


class ToolSnapshot(RegistryModel):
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
    domain: ToolDomain | None = None
    capability: ToolCapability | None = None
    origin: ToolOrigin | None = None
    execution: ToolExecution | None = None
    requirements: ToolRequirements = Field(default_factory=ToolRequirements)
    ui: ToolUi = Field(default_factory=ToolUi)


class ToolRegistrySnapshot(RegistryModel):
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

    def enabled_native_provider_ids(self) -> set[str]:
        return {
            provider.id
            for provider in self.providers
            if provider.kind == "native" and provider.status == "running"
        }

    def enabled_native_tool_names(self) -> set[str]:
        running_native_provider_ids = self.enabled_native_provider_ids()
        return {
            tool.name
            for tool in self.tools
            if tool.kind == "native"
            and tool.enabled
            and tool.provider in running_native_provider_ids
        }

    def enabled_frontend_tool_names(self) -> set[str]:
        running_frontend_provider_ids = {
            provider.id
            for provider in self.providers
            if provider.kind == "frontend" and provider.status == "running"
        }
        return {
            tool.name
            for tool in self.tools
            if tool.kind == "frontend"
            and tool.enabled
            and tool.provider in running_frontend_provider_ids
        }
