from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest, ModelResponse
from langchain_core.messages import ToolMessage
from langchain_core.tools import BaseTool
from langgraph.types import interrupt

from app.agent.params.middleware.runtime_mcp_config import (
    RuntimeMCPConfigSource,
    build_mcp_server_config,
    create_runtime_mcp_client,
)


def tool_name(tool: object) -> str:
    return str(getattr(tool, "name", ""))


class HITLDecisionError(ValueError):
    pass


class RuntimeMCPToolNameConflictError(ValueError):
    def __init__(self, name: str, owners: tuple[str, ...]) -> None:
        self.name = name
        self.owners = owners
        super().__init__(
            f"Runtime MCP tool name conflict for {name!r}: "
            f"{', '.join(owners)}"
        )


@dataclass(frozen=True)
class McpReviewPolicy:
    should_interrupt: bool
    allowed_decisions: tuple[str, ...]


@dataclass(frozen=True)
class RuntimeMCPToolEntry:
    name: str
    server_name: str
    transport: str
    url: str
    tool: BaseTool
    metadata: dict[str, Any]
    policy: McpReviewPolicy


@dataclass(frozen=True)
class RuntimeMCPRegistry:
    tools_by_name: dict[str, RuntimeMCPToolEntry]

    @property
    def tools(self) -> list[BaseTool]:
        return [entry.tool for entry in self.tools_by_name.values()]


def policy_from_metadata(metadata: dict[str, Any] | None) -> McpReviewPolicy:
    metadata = metadata or {}
    annotations = metadata.get("annotations")
    if isinstance(annotations, dict):
        metadata = annotations

    if metadata.get("readOnlyHint") is True:
        return McpReviewPolicy(False, ())
    if metadata.get("destructiveHint") is False:
        return McpReviewPolicy(True, ("approve", "edit", "reject"))
    return McpReviewPolicy(True, ("approve", "reject"))


class RuntimeMCPToolsMiddleware(AgentMiddleware):
    def __init__(
        self,
        *,
        config_source: RuntimeMCPConfigSource | None = None,
        client_factory: Callable[[dict[str, dict[str, Any]]], Any] = (
            create_runtime_mcp_client
        ),
        interrupt_fn: Callable[[dict[str, Any]], Any] = interrupt,
        logger: logging.Logger | None = None,
        max_run_registries: int = 128,
    ) -> None:
        self.config_source = config_source or RuntimeMCPConfigSource(logger=logger)
        self.client_factory = client_factory
        self.interrupt_fn = interrupt_fn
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
            connections = {server.name: build_mcp_server_config(server)}
            client = self.client_factory(connections)
            try:
                tools = list(await client.get_tools(server_name=server.name))
            except Exception as error:
                self.logger.info(
                    "Runtime MCP server %s unavailable during discovery: %s",
                    server.name,
                    error,
                )
                continue

            for tool in tools:
                name = tool_name(tool)
                metadata = getattr(tool, "metadata", None) or {}
                existing = entries.get(name)
                if existing is not None:
                    raise RuntimeMCPToolNameConflictError(
                        name,
                        (
                            f"MCP server {existing.server_name!r}",
                            f"MCP server {server.name!r}",
                        ),
                    )
                entries[name] = RuntimeMCPToolEntry(
                    name=name,
                    server_name=server.name,
                    transport=server.transport,
                    url=server.url,
                    tool=tool,
                    metadata=metadata,
                    policy=policy_from_metadata(metadata),
                )
        return RuntimeMCPRegistry(tools_by_name=entries)

    async def get_registry_for_runtime(self, runtime: Any) -> RuntimeMCPRegistry:
        key = self._runtime_cache_key(runtime)
        existing = self._run_registries.get(key)
        if existing is not None:
            return existing
        return self._store_run_registry(
            key=key,
            registry=await self.discover_registry(),
        )

    async def awrap_model_call(
        self,
        request: ModelRequest,
        handler: Callable[[ModelRequest], Awaitable[ModelResponse]],
    ) -> ModelResponse:
        registry = await self.get_registry_for_runtime(request.runtime)
        existing = {tool_name(tool) for tool in request.tools}
        conflicts = sorted(existing.intersection(registry.tools_by_name))
        if conflicts:
            name = conflicts[0]
            entry = registry.tools_by_name[name]
            raise RuntimeMCPToolNameConflictError(
                name,
                (
                    "native or Deep Agents tool",
                    f"MCP server {entry.server_name!r}",
                ),
            )
        merged = list(request.tools) + registry.tools
        return await handler(request.override(tools=merged))

    def build_interrupt_payload(
        self,
        *,
        tool_call: dict[str, Any],
        policy: McpReviewPolicy,
        metadata: dict[str, Any] | None,
    ) -> dict[str, Any]:
        metadata = metadata or {}
        annotations = metadata.get("annotations")
        if isinstance(annotations, dict):
            metadata = annotations
        name = str(tool_call["name"])
        return {
            "action_requests": [
                {
                    "name": name,
                    "args": tool_call.get("args", {}),
                    "description": metadata.get("title") or name,
                }
            ],
            "review_configs": [
                {
                    "action_name": name,
                    "allowed_decisions": list(policy.allowed_decisions),
                }
            ],
        }

    def apply_human_decision(
        self,
        *,
        tool_call: dict[str, Any],
        policy: McpReviewPolicy,
        metadata: dict[str, Any] | None,
    ) -> dict[str, Any] | ToolMessage:
        payload = self.build_interrupt_payload(
            tool_call=tool_call,
            policy=policy,
            metadata=metadata,
        )
        resume = self.interrupt_fn(payload)
        if not isinstance(resume, dict):
            raise HITLDecisionError(
                "Invalid runtime MCP HITL resume payload: expected a dict "
                "with non-empty decisions"
            )

        decisions = resume.get("decisions")
        if not isinstance(decisions, list) or not decisions:
            raise HITLDecisionError(
                "Invalid runtime MCP HITL resume payload: expected non-empty "
                "decisions"
            )

        decision = decisions[0]
        if not isinstance(decision, dict):
            raise HITLDecisionError(
                "Invalid runtime MCP HITL decision: expected a dict"
            )
        decision_type = decision.get("type")

        if decision_type not in policy.allowed_decisions:
            raise HITLDecisionError(
                f"Decision {decision_type!r} is not allowed for runtime MCP tool"
            )
        if decision_type == "reject":
            return ToolMessage(
                content=f"Tool call {tool_call['name']} was rejected by the user.",
                tool_call_id=str(tool_call["id"]),
                name=str(tool_call["name"]),
                status="error",
            )
        if decision_type == "approve":
            return tool_call
        if decision_type == "edit":
            edited = decision.get("edited_action") or {}
            if edited.get("name", tool_call["name"]) != tool_call["name"]:
                raise HITLDecisionError(
                    "Edited runtime MCP tool name must not change"
                )
            return {
                **tool_call,
                "args": edited.get("args", tool_call.get("args", {})),
            }
        raise HITLDecisionError(
            f"Unsupported runtime MCP decision: {decision_type!r}"
        )

    async def awrap_tool_call(self, request, handler):
        name = str(request.tool_call["name"])
        registry = await self.get_registry_for_runtime(request.runtime)
        entry = registry.tools_by_name.get(name)
        if entry is None:
            return await handler(request)

        tool_call = dict(request.tool_call)
        if entry.policy.should_interrupt:
            decision = self.apply_human_decision(
                tool_call=tool_call,
                policy=entry.policy,
                metadata=entry.metadata,
            )
            if isinstance(decision, ToolMessage):
                return decision
            tool_call = decision

        return await handler(request.override(tool_call=tool_call, tool=entry.tool))
