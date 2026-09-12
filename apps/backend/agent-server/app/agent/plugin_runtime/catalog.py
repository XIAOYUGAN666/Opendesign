from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING, Any

from langchain_core.tools import BaseTool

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


@dataclass(frozen=True, slots=True)
class PluginToolCatalog:
    tools_by_adapter_name: Mapping[str, PluginToolEntry] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "tools_by_adapter_name",
            MappingProxyType(dict(self.tools_by_adapter_name)),
        )

    @property
    def tools(self) -> list[BaseTool]:
        return [entry.tool for entry in self.tools_by_adapter_name.values()]

    async def get_registry_for_runtime(self, runtime: Any) -> PluginToolCatalog:
        return self

    async def refresh_registry_for_runtime(self, runtime: Any) -> PluginToolCatalog:
        # The run catalog is immutable. Live admission is owned by the execution gate.
        return self
