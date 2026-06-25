from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from app.agent.capabilities.models import CapabilityRegistry
from app.agent.tools.inventory import ToolInventory, build_tool_inventory
from app.agent.tools.metadata import ToolMetadata
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntimeState
from app.mcp.session_manager import McpRuntimeProviderSpec
from app.tools.catalog import load_frontend_tool_inventory, load_native_tool_inventory


@dataclass(frozen=True)
class LoadedToolInventory:
    tools: list[Any]
    inventory: ToolInventory


async def load_tool_inventory(
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
    *,
    session_manager: Any,
) -> LoadedToolInventory:
    native_tools = load_native_tool_inventory(runtime)
    frontend_tools = load_frontend_tool_inventory(runtime)
    mcp_tools, failures = await session_manager.load_runtime_tools(
        mcp_runtime_provider_specs(runtime)
    )
    logger = logging.getLogger("agent.tools")
    for failure in failures:
        logger.warning(
            "mcp_provider_failed",
            extra={"provider_id": failure.provider_id, "error": failure.error},
        )

    all_tools = [*native_tools, *mcp_tools, *frontend_tools]
    metadata = static_tool_metadata(capabilities, runtime)
    handlers = {
        getattr(tool, "name", ""): tool
        for tool in all_tools
        if getattr(tool, "name", None)
    }
    inventory = build_tool_inventory(
        capabilities=capabilities,
        runtime=runtime,
        metadata=metadata,
        handlers=handlers,
    )
    allowed_tool_names = {item.name for item in inventory.items}
    return LoadedToolInventory(
        tools=[
            tool
            for tool in all_tools
            if getattr(tool, "name", None) in allowed_tool_names
        ],
        inventory=inventory,
    )


def mcp_runtime_provider_specs(runtime: ToolRuntimeState) -> list[McpRuntimeProviderSpec]:
    specs: list[McpRuntimeProviderSpec] = []
    for provider in runtime.providers:
        if provider.status != "running" or not provider.endpoint:
            continue
        specs.append(
            McpRuntimeProviderSpec(
                providerId=provider.providerId,
                endpoint=provider.endpoint,
                sessionMode=provider.sessionMode or "stateful",
                runtimeRevision=runtime.revision,
            )
        )
    return specs


def static_tool_metadata(
    capabilities: CapabilityRegistry,
    runtime: ToolRuntimeState,
) -> list[ToolMetadata]:
    metadata: list[ToolMetadata] = []
    for tool in runtime.tools:
        try:
            capability = capabilities.by_id(tool.capabilityId)
        except KeyError:
            continue
        if capability.providerId != tool.providerId:
            continue
        metadata.append(
            ToolMetadata(
                name=tool.toolName,
                capabilityId=tool.capabilityId,
                providerId=tool.providerId,
                action=tool.action,
                risks=tool.risks,
                execution=tool.execution,
                schemaKnownAtStartup=True,
            )
        )
    return metadata


def running_mcp_provider_ids(runtime: ToolRuntimeState) -> set[str]:
    return {
        provider.providerId
        for provider in runtime.providers
        if provider.status == "running" and provider.endpoint
    }

