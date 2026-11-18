from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from langchain_core.tools import BaseTool

from app.agent.plugin_runtime.errors import PluginRuntimeError
@dataclass(frozen=True, slots=True)
class PluginIdentity:
    packageId: str
    sourceIdentity: str


def stable_tool_name(identity: PluginIdentity, native_name: str, *, server: str | None = None) -> str:
    """Version 1 model projection; never a native MCP routing identity."""
    namespace = identity.packageId.replace("-", "_")
    ordinary = namespace + "__" + native_name
    if (
        server is None
        and re.fullmatch(r"[a-z][a-z0-9]*(?:-[a-z0-9]+)*", identity.packageId)
        and re.fullmatch(r"[A-Za-z][A-Za-z0-9]*(?:_[A-Za-z0-9]+)*", native_name)
        and len(ordinary) <= 64
    ):
        return ordinary

    def stem(value: str, fallback: str) -> str:
        value = re.sub(r"_+", "_", re.sub(r"[^A-Za-z0-9_]", "_", value)).strip("_")
        if not value:
            return fallback
        return value if value[0].isascii() and value[0].isalpha() else fallback + "_" + value

    namespace = stem(identity.packageId, "plugin")[:16].rstrip("_")
    tool_label = native_name if server is None else f"{server}_{native_name}"
    native = stem(tool_label, "tool")[: 45 - len(namespace) - 2].rstrip("_")
    key = [identity.sourceIdentity, identity.packageId, native_name]
    if server is not None:
        key.append(server)
    canonical = json.dumps(
        key,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )
    suffix = hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]
    return namespace + "__" + native + "__h" + suffix


def validate_tool_aliases(
    entries: Sequence[PluginToolEntry], reserved_names: frozenset[str]
) -> None:
    seen = set(reserved_names)
    for entry in entries:
        if entry.adapter_tool_name in seen:
            raise PluginRuntimeError("toolAliasCollision")
        seen.add(entry.adapter_tool_name)

if TYPE_CHECKING:
    from app.agent.params.middleware.approval.types import ToolIdentity, ToolRisk


@dataclass(frozen=True, slots=True)
class PluginToolEntry:
    identity: ToolIdentity
    adapter_tool_name: str
    native_tool_name: str
    connector_instance_id: str
    generation: int
    schema_digest: str
    tool: BaseTool
    metadata: Mapping[str, Any]
    risk: ToolRisk
    annotation_revision: str
    preference_revision: int = 1
    approval_preference: str = "ask"
    plugin_identity: PluginIdentity | None = None
    package_id: str | None = None


@dataclass(frozen=True, slots=True)
class PluginToolCatalog:
    tools_by_adapter_name: Mapping[str, PluginToolEntry] = field(default_factory=dict)
    action_bindings: Mapping[str, Mapping[str, object]] = field(default_factory=dict)
    unavailable_servers: tuple[tuple[str, str], ...] = ()
    server_failures: tuple[tuple[str, str, str], ...] = ()

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "tools_by_adapter_name",
            MappingProxyType(dict(self.tools_by_adapter_name)),
        )
        object.__setattr__(self, "action_bindings", MappingProxyType({
            name: MappingProxyType(dict(binding)) for name, binding in self.action_bindings.items()
        }))

    @property
    def tools(self) -> list[BaseTool]:
        return [entry.tool for entry in self.tools_by_adapter_name.values()]

    async def get_registry_for_runtime(self, runtime: Any) -> PluginToolCatalog:
        return self

    async def refresh_registry_for_runtime(self, runtime: Any) -> PluginToolCatalog:
        # The run catalog is immutable. Live admission is owned by the execution gate.
        return self
