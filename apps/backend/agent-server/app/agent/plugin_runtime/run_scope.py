from __future__ import annotations

import asyncio
import os
from contextlib import AsyncExitStack, asynccontextmanager
from dataclasses import replace

from langgraph_sdk import get_client

from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.plugin_runtime.composition import get_plugin_runtime_composition
from app.agent.plugin_runtime.discovery import discover_connector
from app.agent.plugin_runtime.execution_gate import wrap_plugin_tool
from app.agent.plugin_runtime.preferences import (
    PluginPreferences,
    PublicPluginPreferenceStoreAdapter,
)
from app.agent.plugin_runtime.registry import PluginRuntimeError
from app.workspace_runtime.environment import load_permission_profile_control_environment


@asynccontextmanager
async def public_preferences():
    environment = load_permission_profile_control_environment(os.environ)
    headers = {
        "authorization": "Bearer "
        + environment.agent_server_runtime_token.get_secret_value()
    }
    async with get_client(url=environment.agent_server_url, headers=headers) as client:
        yield PluginPreferences(
            PublicPluginPreferenceStoreAdapter(client),
            get_plugin_runtime_composition().writer_lock,
        )


@asynccontextmanager
async def plugin_run_scope(
    *, composition=None, preferences=None, discover=discover_connector
):
    composition = composition or get_plugin_runtime_composition()
    eligible = await composition.registry.eligible()
    if not eligible:
        yield PluginToolCatalog()
        return
    async with AsyncExitStack() as stack:
        if preferences is None:
            preferences = await stack.enter_async_context(public_preferences())
        entries = {}
        for descriptor in eligible:
            connector_stack = AsyncExitStack()
            connector_entries = {}
            try:
                async with asyncio.timeout(10):
                    discovered = await connector_stack.enter_async_context(
                        discover(descriptor, cache_mode="use")
                    )
                names = {
                    entry.native_tool_name
                    for entry in discovered.catalog.tools_by_adapter_name.values()
                }
                selected = await preferences.read(
                    descriptor.connectorInstanceId,
                    names,
                    package_id=descriptor.packageId,
                    generation=descriptor.generation,
                    tool_catalog_digest=discovered.digest,
                )
                for name, entry in discovered.catalog.tools_by_adapter_name.items():
                    choice = selected.selection(entry.native_tool_name)
                    if not choice.enabled:
                        continue
                    if name in entries:
                        raise PluginRuntimeError("toolNameConflict")
                    connector_entries[name] = replace(
                        entry,
                        preference_revision=selected.revision,
                        approval_preference=choice.approval,
                        tool=wrap_plugin_tool(
                            entry.tool,
                            descriptor=descriptor,
                            native_name=entry.native_tool_name,
                            preference_revision=selected.revision,
                            registry=composition.registry,
                            preferences=preferences,
                        ),
                    )
            except Exception as error:
                await connector_stack.aclose()
                await composition.registry.invalidate(
                    descriptor,
                    error.category
                    if isinstance(error, PluginRuntimeError)
                    else "connectorUnavailable",
                )
                continue
            except BaseException:
                await connector_stack.aclose()
                raise
            entries.update(connector_entries)
            stack.push_async_callback(connector_stack.aclose)
        yield PluginToolCatalog(entries)
