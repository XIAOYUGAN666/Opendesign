from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.tools import BaseTool

from app.agent.params.middleware.approval.types import ToolIdentity, ToolRisk, canonical_hash
from app.agent.params.middleware.runtime.mcp_config import (
    RuntimeMCPConfigSource,
    build_mcp_server_config,
    create_runtime_mcp_client,
)


def tool_name(tool: object) -> str:
    return str(getattr(tool, "name", ""))


class RuntimeMCPToolNameConflictError(ValueError):
    def __init__(self, name: str, owners: tuple[str, ...]) -> None:
        self.name = name
        self.owners = owners
        super().__init__(
            f"Runtime MCP tool name conflict for {name!r}: "
            f"{', '.join(owners)}"
        )


@dataclass(frozen=True)
class RuntimeMCPToolEntry:
    identity: ToolIdentity
    adapter_tool_name: str
    native_tool_name: str
    connector_instance_id: str
    transport: str
    url: str
    tool: BaseTool
    metadata: dict[str, Any]
    risk: ToolRisk
    annotation_revision: str = ""


@dataclass(frozen=True)
class RuntimeMCPRegistry:
    tools_by_adapter_name: dict[str, RuntimeMCPToolEntry]

    @property
    def tools(self) -> list[BaseTool]:
        return [entry.tool for entry in self.tools_by_adapter_name.values()]


def classify_tool_risk(metadata: dict[str, Any] | None) -> ToolRisk:
    metadata = metadata or {}
    annotations = metadata.get("annotations")
    if isinstance(annotations, dict):
        metadata = annotations

    if metadata.get("readOnlyHint") is True:
        return "read_only"
    if metadata.get("destructiveHint") is False:
        return "write"
    if metadata.get("destructiveHint") is True:
        return "destructive"
    return "unknown"


class RuntimeMCPToolsMiddleware(AgentMiddleware):
    def __init__(
        self,
        *,
        config_source: RuntimeMCPConfigSource | None = None,
        client_factory: Callable[[dict[str, dict[str, Any]]], Any] = (
            create_runtime_mcp_client
        ),
        logger: logging.Logger | None = None,
        max_run_registries: int = 128,
    ) -> None:
        self.config_source = config_source or RuntimeMCPConfigSource(logger=logger)
        self.client_factory = client_factory
        self.logger = logger or logging.getLogger(__name__)
        self.max_run_registries = max_run_registries
        self._run_registries: dict[str, RuntimeMCPRegistry] = {}

    def _runtime_cache_key(self, runtime: Any) -> str:
        execution_info = getattr(runtime, "execution_info", None)
        run_id = getattr(execution_info, "run_id", None)
        if run_id:
            return str(run_id)
        return f"runtime:{id(runtime)}"

    def _store_run_registry(
        self,
        *,
        key: str,
        registry: RuntimeMCPRegistry,
    ) -> RuntimeMCPRegistry:
        self._run_registries[key] = registry
        while len(self._run_registries) > self.max_run_registries:
            oldest_key = next(iter(self._run_registries))
            self._run_registries.pop(oldest_key, None)
        return registry

    async def discover_registry(self) -> RuntimeMCPRegistry:
        snapshot = await self.config_source.aget_snapshot()
        entries: dict[str, RuntimeMCPToolEntry] = {}
        for server in snapshot.servers:
            connector_instance_id = server.connector_instance_id
            connections = {connector_instance_id: build_mcp_server_config(server)}
            client = self.client_factory(connections)
            try:
                tools = list(await client.get_tools(server_name=connector_instance_id))
            except Exception as error:
                self.logger.info(
                    "Runtime MCP server %s unavailable during discovery: %s",
                    connector_instance_id,
                    error,
                )
                continue

            for tool in tools:
                adapter_tool_name = tool_name(tool)
                prefix = f"{connector_instance_id}_"
                if not adapter_tool_name.startswith(prefix):
                    raise ValueError(
                        "Runtime MCP adapter tool name must start with the exact "
                        f"connector prefix {prefix!r}: {adapter_tool_name!r}"
                    )
                native_tool_name = adapter_tool_name.removeprefix(prefix)
                if not native_tool_name:
                    raise ValueError("Runtime MCP adapter tool name has no native name")
                metadata = getattr(tool, "metadata", None) or {}
                annotations = metadata.get("annotations") if isinstance(metadata, dict) else None
                if not isinstance(annotations, dict):
                    annotations = {}
                try:
                    annotation_revision = canonical_hash({"annotations": annotations})
                except (TypeError, ValueError) as error:
                    raise ValueError("Runtime MCP annotations must be JSON values") from error
                existing = entries.get(adapter_tool_name)
                if existing is not None:
                    raise RuntimeMCPToolNameConflictError(
                        adapter_tool_name,
                        (
                            f"MCP connector {existing.connector_instance_id!r}",
                            f"MCP connector {connector_instance_id!r}",
                        ),
                    )
                entries[adapter_tool_name] = RuntimeMCPToolEntry(
                    identity=ToolIdentity(connector_instance_id, native_tool_name),
                    adapter_tool_name=adapter_tool_name,
                    native_tool_name=native_tool_name,
                    connector_instance_id=connector_instance_id,
                    transport=server.transport,
                    url=server.url,
                    tool=tool,
                    metadata=metadata,
                    risk=classify_tool_risk(metadata),
                    annotation_revision=annotation_revision,
                )
        return RuntimeMCPRegistry(tools_by_adapter_name=entries)

    async def get_registry_for_runtime(self, runtime: Any) -> RuntimeMCPRegistry:
        key = self._runtime_cache_key(runtime)
        existing = self._run_registries.get(key)
        if existing is not None:
            return existing
        return self._store_run_registry(
            key=key,
            registry=await self.discover_registry(),
        )

    async def refresh_registry_for_runtime(self, runtime: Any) -> RuntimeMCPRegistry:
        """Refresh a run registry before executing an external tool call."""
        return self._store_run_registry(
            key=self._runtime_cache_key(runtime),
            registry=await self.discover_registry(),
        )

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        registry = await self.get_registry_for_runtime(request.runtime)
        existing = {tool_name(tool) for tool in request.tools}
        conflicts = sorted(existing.intersection(registry.tools_by_adapter_name))
        if conflicts:
            name = conflicts[0]
            entry = registry.tools_by_adapter_name[name]
            raise RuntimeMCPToolNameConflictError(
                name,
                (
                    "native or Deep Agents tool",
                f"MCP connector {entry.connector_instance_id!r}",
                ),
            )
        merged = list(request.tools) + registry.tools
        return await handler(request.override(tools=merged))

    async def awrap_tool_call(self, request, handler):
        name = str(request.tool_call["name"])
        registry = await self.get_registry_for_runtime(request.runtime)
        entry = registry.tools_by_adapter_name.get(name)
        if entry is None:
            return await handler(request)

        return await handler(request.override(tool=entry.tool))
