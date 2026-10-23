from __future__ import annotations

from contextlib import AsyncExitStack
from typing import Any

from langchain_core.tools import BaseTool, StructuredTool, ToolException
from langgraph.errors import GraphInterrupt

from app.agent.plugin_runtime.preferences import PluginPreferences
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import (
    ConnectorDescriptorV1,
    ConnectorDescriptorV2,
    ToolPreferenceV2,
)


class PluginAdmissionError(PluginRuntimeError):
    """Local refusal before the MCP coroutine starts; never a peer outcome."""


def wrap_plugin_tool(
    tool: BaseTool,
    *,
    descriptor: ConnectorDescriptorV1 | ConnectorDescriptorV2,
    native_name: str,
    preference_revision: int | None = None,
    registry: PluginRegistry,
    preferences: PluginPreferences | None = None,
    frozen_selection: ToolPreferenceV2 | None = None,
    scope_ref: str | None = None,
) -> BaseTool:
    if not isinstance(tool, StructuredTool) or tool.coroutine is None:
        raise PluginRuntimeError("unsupportedAdapterTool")
    invoke = tool.coroutine

    if isinstance(descriptor, ConnectorDescriptorV2):
        if frozen_selection is None or not scope_ref:
            raise PluginRuntimeError("missingFrozenSelection")
        choice = ToolPreferenceV2.model_validate(frozen_selection.model_dump())
        if choice.nativeToolName != native_name:
            raise PluginRuntimeError("toolIdentityMismatch")

        async def guarded_frozen(**arguments: Any):
            if choice.permission == "disabled":
                raise PluginAdmissionError("toolBlocked")
            if descriptor.connectionState != "connected":
                raise PluginAdmissionError("engineeringConnectionUnavailable")
            admit_scope = getattr(registry, "admit_scope", None)
            if admit_scope is None:
                # T20 owns real retained-scope membership and live safety admission.
                # Never weaken this into the V1 ordinary attachment gate.
                raise PluginAdmissionError("unsupportedScopeAdmission")
            async with AsyncExitStack() as stack:
                try:
                    await stack.enter_async_context(admit_scope(descriptor, scope_ref=scope_ref))
                except PluginRuntimeError as error:
                    raise PluginAdmissionError(error.category) from None
                try:
                    return await invoke(**arguments)
                except (GraphInterrupt, ToolException, PluginRuntimeError):
                    raise
                except Exception:  # noqa: BLE001 - any post-dispatch failure must preserve unknown outcome.
                    raise PluginRuntimeError("resultUnknown") from None

        # The official adapter otherwise turns isError into an ordinary error
        # ToolMessage and loses structured unknown-result evidence. Preserve the
        # exception so the existing durable ExecutionGate records unknown/no replay.
        return tool.model_copy(update={"coroutine": guarded_frozen, "handle_tool_error": False})

    if preferences is None or preference_revision is None:
        raise PluginRuntimeError("missingPreferences")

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
            except (GraphInterrupt, ToolException, PluginRuntimeError):
                raise
            except Exception:
                # Once the MCP coroutine starts, a transport failure cannot prove whether
                # Rhino observed the command. Never leak peer details or replay it.
                raise PluginRuntimeError("resultUnknown") from None

    return tool.model_copy(update={"coroutine": guarded})
