from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.agent.capabilities.models import CapabilityRegistry
from app.agent.policy.models import HarnessPolicy
from app.agent.tools.metadata import ToolMetadata
from app.agent.tools.runtime_state import ToolRuntimeState


class ToolInventoryItem(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    name: str
    capabilityId: str
    providerId: str
    action: str
    risks: list[str] = Field(min_length=1)
    execution: Literal["server", "mcp", "client"]
    schemaKnownAtStartup: bool
    handler: Any | None = None

    def without_handler(self) -> ToolInventoryItem:
        if self.handler is None:
            return self
        return self.model_copy(update={"handler": None})


class ToolInventory(BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    items: list[ToolInventoryItem]

    def without_handlers(self) -> ToolInventory:
        return ToolInventory(items=[item.without_handler() for item in self.items])

    @classmethod
    def from_metadata(
        cls,
        metadata: Sequence[ToolMetadata],
        *,
        handlers: Mapping[str, Any] | None = None,
    ) -> ToolInventory:
        handlers = handlers or {}
        return cls(
            items=[
                ToolInventoryItem(
                    name=item.name,
                    capabilityId=item.capabilityId,
                    providerId=item.providerId,
                    action=item.action,
                    risks=item.risks,
                    execution=item.execution,
                    schemaKnownAtStartup=item.schemaKnownAtStartup,
                    handler=handlers.get(item.name),
                )
                for item in metadata
            ]
        )

    def by_name(self, name: str) -> ToolInventoryItem:
        for item in self.items:
            if item.name == name:
                return item
        raise KeyError(name)


def build_tool_inventory(
    *,
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
    metadata: Sequence[ToolMetadata],
    handlers: Mapping[str, Any] | None = None,
) -> ToolInventory:
    metadata_by_name = {item.name: item for item in metadata}
    items: list[ToolMetadata] = []
    for tool in runtime.tools:
        item = metadata_by_name.get(tool.toolName)
        if item is None:
            continue
        capability = capabilities.by_id(item.capabilityId)
        if capability.providerId != item.providerId:
            continue
        if tool.capabilityId != item.capabilityId or tool.providerId != item.providerId:
            continue
        items.append(item)
    return ToolInventory.from_metadata(items, handlers=handlers)


def resolve_visible_inventory_tool_names(
    inventory: ToolInventory,
    *,
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
    policy: HarnessPolicy,
) -> list[str]:
    runtime_by_name = {tool.toolName: tool for tool in runtime.tools}
    running_provider_ids = runtime.running_provider_ids()
    visible: list[str] = []
    for item in inventory.items:
        runtime_tool = runtime_by_name.get(item.name)
        if runtime_tool is None:
            continue
        if not runtime_tool.enabled or item.providerId not in running_provider_ids:
            continue
        capability = capabilities.by_id(item.capabilityId)
        if capability.domain not in policy.allowedDomains:
            continue
        if item.action not in policy.allowedActions:
            continue
        if not set(item.risks).issubset(set(policy.allowedRisks)):
            continue
        visible.append(item.name)
    return visible
