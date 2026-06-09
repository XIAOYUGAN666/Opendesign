from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

CapabilityType = Literal["tool", "resource", "prompt"]
RuntimeType = Literal["local", "remote"]
TransportType = Literal["http", "stdio", "streamable-http"]
AuthMode = Literal["none", "local_secret", "bearer", "oauth_reserved"]
RiskLevel = Literal["read", "high"]


@dataclass(frozen=True, slots=True)
class ConnectorCapabilities:
    tools: bool = True
    resources: bool = False
    prompts: bool = False


@dataclass(frozen=True, slots=True)
class ConnectorManifest:
    connector_id: str
    display_name: str
    vendor: str
    runtime_type: RuntimeType
    transport: TransportType
    adapter_key: str
    auth_modes: list[AuthMode]
    capabilities: ConnectorCapabilities
    display: dict[str, Any] = field(default_factory=dict)
    defaults: dict[str, Any] = field(default_factory=dict)
    tool_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    resource_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)
    prompt_overrides: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CapabilityDescriptor:
    type: CapabilityType
    connector_id: str
    name: str
    canonical_name: str
    description: str = ""
    input_schema: dict[str, Any] = field(default_factory=dict)
    risk_level: RiskLevel = "high"
    requires_confirmation: bool = True
    enabled_by_default: bool = False
    display: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ThreadMcpSettings:
    thread_id: str
    enabled_connectors: list[str]
    enabled_tools: dict[str, list[str]]
    disabled_tools: dict[str, list[str]]
    updated_at: str


@dataclass(frozen=True, slots=True)
class AgentStateMcpSnapshot:
    enabled_connectors: list[str]
    enabled_tools: list[str]
    catalog_revision: str
