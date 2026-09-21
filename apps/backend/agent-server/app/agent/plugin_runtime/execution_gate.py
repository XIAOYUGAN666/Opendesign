from __future__ import annotations

from contextlib import AsyncExitStack
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool, ToolException

from app.agent.plugin_runtime.preferences import PluginPreferences
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import ConnectorDescriptorV1


def wrap_plugin_tool(
    tool: BaseTool,
    *,
    descriptor: ConnectorDescriptorV1,
    native_name: str,
    preference_revision: int,
    registry: PluginRegistry,
    preferences: PluginPreferences,
) -> BaseTool:
    if not isinstance(tool, StructuredTool) or tool.coroutine is None:
        raise PluginRuntimeError("unsupportedAdapterTool")
    invoke = tool.coroutine

    async def guarded(**arguments: Any):
        async with AsyncExitStack() as stack:
            # Preference writes and gate acquisition share this process-owned lock.
            # Release it before MCP I/O so a user may disable/drain a busy connector.
            async with preferences.writer_lock:
                current = await preferences.read(
                    descriptor.connectorInstanceId,
                    {native_name},
                    package_id=descriptor.packageId,
                    generation=descriptor.generation,
                    tool_catalog_digest=descriptor.toolCatalogDigest,
                )
                choice = current.selection(native_name)
                if current.revision != preference_revision or not choice.enabled:
                    raise PluginRuntimeError("toolSelectionChanged")
                if choice.approval == "block":
                    raise PluginRuntimeError("toolBlocked")
                await stack.enter_async_context(registry.admit(descriptor))
            try:
                return await invoke(**arguments)
            except (ToolException, PluginRuntimeError):
                raise
            except Exception:
                # Once the MCP coroutine starts, a transport failure cannot prove whether
                # Rhino observed the command. Never leak peer details or replay it.
                raise PluginRuntimeError("resultUnknown") from None

    return tool.model_copy(update={"coroutine": guarded})
