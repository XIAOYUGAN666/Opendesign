from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

RuntimeKind = Literal["local_http", "remote_http"]
TransportType = Literal["http", "streamable-http"]
AuthMode = Literal["none", "local_secret", "bearer", "oauth_reserved"]
CapabilityType = Literal["tool", "resource", "prompt"]
RiskLevel = Literal["read", "high"]
ConnectorStatusName = Literal[
    "stopped",
    "starting",
    "running_discovering",
    "ready",
    "discovery_failed",
    "error",
]


@dataclass(frozen=True, slots=True)
class RuntimeConfig:
    kind: RuntimeKind
    adapter: str
    default_host: str = "127.0.0.1"
    default_port: int = 8000
    default_path: str = "/mcp"
    default_transport: TransportType = "streamable-http"
    timeout_seconds: int = 1800
    module: str | None = None
    python: str | None = None
    url: str | None = None


@dataclass(frozen=True, slots=True)
class AuthConfig:
    modes: list[AuthMode]
    internal_header: str = "Authorization"
    internal_scheme: str = "Bearer"


@dataclass(frozen=True, slots=True)
class ProfileConfig:
    description: str = ""
    includes: list[str] = field(default_factory=list)
    tools: list[str] = field(default_factory=list)
    disabled_tools: list[str] = field(default_factory=list)
    skill_injection: str | None = None


@dataclass(frozen=True, slots=True)
class SkillConfig:
    name: str
    injection: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ConnectorManifest:
    id: str
    display_name: str
    vendor: str
    runtime: RuntimeConfig
    auth: AuthConfig
    profiles: dict[str, ProfileConfig]
    skill: SkillConfig | None = None
    policy: dict[str, Any] = field(default_factory=dict)
    display: dict[str, Any] = field(default_factory=dict)
    tools: dict[str, dict[str, Any]] = field(default_factory=dict)
    resources: dict[str, dict[str, Any]] = field(default_factory=dict)
    prompts: dict[str, dict[str, Any]] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class CapabilityDescriptor:
    type: CapabilityType
    connector_id: str
    name: str
    canonical_name: str
    description: str = ""
    input_schema: dict[str, Any] = field(default_factory=dict)
    output_schema: dict[str, Any] = field(default_factory=dict)
    annotations: dict[str, Any] = field(default_factory=dict)
    risk_level: RiskLevel = "high"
    requires_confirmation: bool = True
    enabled_by_default: bool = True
    disabled_by_default: bool = False
    profiles: list[str] = field(default_factory=list)
    display: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ConnectorStatus:
    connector_id: str
    status: ConnectorStatusName
    ready: bool = False
    running: bool = False
    pid: int | None = None
    auth_required: bool = False
    error: str | None = None


@dataclass(frozen=True, slots=True)
class ThreadConnectorSettings:
    enabled: bool = False
    profile: str | None = None
    enabled_tools: list[str] = field(default_factory=list)
    disabled_tools: list[str] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class ThreadMcpSettings:
    thread_id: str
    catalog_revision: str = ""
    connectors: dict[str, ThreadConnectorSettings] = field(default_factory=dict)
    updated_at: str = ""


@dataclass(frozen=True, slots=True)
class McpStoredServer:
    id: str
    name: str
    transport: str
    url: str
    auth: dict[str, Any] = field(default_factory=lambda: {"type": "none"})
    profile: str = "read_only"
    connected: bool = False


@dataclass(frozen=True, slots=True)
class McpStorageDocument:
    servers: list[McpStoredServer] = field(default_factory=list)
