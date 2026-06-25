from __future__ import annotations

from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain.agents.middleware.types import ToolCallRequest

from app.agent.tools.dynamic_runtime import (
    DynamicToolDiscovery,
    DynamicToolRecord,
    DynamicToolRuntime,
)
from app.agent.tools.inventory import ToolInventory, ToolInventoryItem


class DynamicCapabilityToolsMiddleware(AgentMiddleware):
    tools = ()

    def __init__(self, runtime: DynamicToolRuntime) -> None:
        self.runtime = runtime

    def wrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        state = _request_state(request.state)
        discovery = self.runtime.discover(state)
        next_state = _state_with_discovery(state, discovery)
        tools = _append_dynamic_tools(request.tools or [], discovery)
        return handler(request.override(tools=tools, state=next_state))

    async def awrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        state = _request_state(request.state)
        discovery = await self.runtime.adiscover(state)
        next_state = _state_with_discovery(state, discovery)
        tools = _append_dynamic_tools(request.tools or [], discovery)
        return await handler(request.override(tools=tools, state=next_state))

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        state = _request_state(request.state)
        discovery = self.runtime.discover(state)
        next_state = _state_with_discovery(state, discovery)
        record = discovery.by_name(str(request.tool_call["name"]))
        if record is None:
            return handler(request.override(state=next_state))
        bound = request.override(tool=record.tool, state=next_state)
        with self.runtime.serialized_tool_call(next_state, record.item):
            return handler(bound)

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        state = _request_state(request.state)
        discovery = await self.runtime.adiscover(state)
        next_state = _state_with_discovery(state, discovery)
        record = discovery.by_name(str(request.tool_call["name"]))
        if record is None:
            return await handler(request.override(state=next_state))
        bound = request.override(tool=record.tool, state=next_state)
        async with self.runtime.aserialized_tool_call(next_state, record.item):
            return await handler(bound)


def _append_dynamic_tools(
    tools: list[Any],
    discovery: DynamicToolDiscovery,
) -> list[Any]:
    existing = {str(getattr(tool, "name", "")) for tool in tools}
    appended = list(tools)
    for tool in discovery.tools:
        name = str(getattr(tool, "name", ""))
        if name and name not in existing:
            appended.append(tool)
            existing.add(name)
    return appended


def _state_with_discovery(
    state: dict[str, Any],
    discovery: DynamicToolDiscovery,
) -> dict[str, Any]:
    next_state = state
    visible_names = _unique(
        [
            *[str(name) for name in state.get("visibleToolNames", [])],
            *[record.name for record in discovery.records],
        ]
    )
    hidden = _merge_hidden_tools(
        state.get("hiddenToolsWithReasons", []),
        discovery.hiddenToolsWithReasons,
    )
    next_state["visibleToolNames"] = visible_names
    next_state["hiddenToolsWithReasons"] = hidden
    next_state["inventory"] = _merge_inventory(
        state.get("inventory"),
        discovery.inventory,
    )
    next_state["dynamicToolNames"] = [record.name for record in discovery.records]
    next_state["toolMetadataByName"] = _merge_tool_metadata(
        state.get("toolMetadataByName", {}),
        discovery.records,
    )
    return next_state


def _request_state(raw_state: object) -> dict[str, Any]:
    return raw_state if isinstance(raw_state, dict) else {}


def _merge_inventory(
    existing: object,
    dynamic_inventory: ToolInventory,
) -> ToolInventory:
    existing_items = existing.items if isinstance(existing, ToolInventory) else []
    by_name: dict[str, ToolInventoryItem] = {item.name: item for item in existing_items}
    for item in dynamic_inventory.items:
        by_name[item.name] = item
    return ToolInventory(items=list(by_name.values())).without_handlers()


def _merge_tool_metadata(
    existing: object,
    records: list[DynamicToolRecord],
) -> dict[str, dict[str, object]]:
    metadata = dict(existing) if isinstance(existing, dict) else {}
    for record in records:
        metadata[record.name] = {
            "capability_id": record.item.capabilityId,
            "provider_id": record.item.providerId,
            "action": record.item.action,
            "risks": list(record.item.risks),
        }
    return metadata


def _merge_hidden_tools(
    existing: object,
    discovered: list[dict[str, str]],
) -> list[dict[str, str]]:
    hidden: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for item in [*(existing if isinstance(existing, list) else []), *discovered]:
        if not isinstance(item, dict):
            continue
        tool_name = str(item.get("tool_name", ""))
        reason = str(item.get("reason", ""))
        key = (tool_name, reason)
        if tool_name and reason and key not in seen:
            hidden.append({"tool_name": tool_name, "reason": reason})
            seen.add(key)
    return hidden


def _unique(names: list[str]) -> list[str]:
    result: list[str] = []
    seen: set[str] = set()
    for name in names:
        if name and name not in seen:
            result.append(name)
            seen.add(name)
    return result
