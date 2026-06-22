from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from langchain.agents.middleware import AgentMiddleware, ModelRequest
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage

from app.tool_registry.reader import read_tool_registry
from app.tool_registry.schema import ToolRegistrySnapshot


class ToolRegistryFilteringMiddleware(AgentMiddleware):
    tools = ()

    def __init__(
        self,
        registry_path: str | Path,
        logger: logging.Logger | None = None,
    ) -> None:
        self.registry_path = Path(registry_path)
        self.logger = logger or logging.getLogger("agent.tools")

    def _read_registry(self) -> ToolRegistrySnapshot:
        return read_tool_registry(self.registry_path)

    def _visible_tool_names(self) -> set[str]:
        registry = self._read_registry()
        running_provider_ids = {
            provider.id
            for provider in registry.providers
            if provider.status == "running"
            and (
                provider.kind != "mcp"
                or provider.endpoint is not None
            )
        }
        return {
            tool.name
            for tool in registry.tools
            if tool.enabled and tool.provider in running_provider_ids
        }

    def _filter_request(self, request: ModelRequest) -> ModelRequest:
        visible_names = self._visible_tool_names()
        filtered_tools = [
            tool for tool in request.tools if _tool_name(tool) in visible_names
        ]
        hidden_count = len(request.tools) - len(filtered_tools)
        if hidden_count:
            self.logger.info(
                "tool_registry_filtered_tools",
                extra={"hidden_tool_count": hidden_count},
            )
        return request.override(tools=filtered_tools)

    def _guard_tool_call(self, request: ToolCallRequest) -> ToolMessage | None:
        tool_name = request.tool_call["name"]
        if tool_name in self._visible_tool_names():
            return None
        self.logger.warning(
            "tool_registry_rejected_disabled_tool",
            extra={"tool_name": tool_name},
        )
        return ToolMessage(
            content=f"Tool {tool_name} is disabled by OpenDesign Tool Registry.",
            tool_call_id=request.tool_call["id"],
            name=tool_name,
            status="error",
        )

    def wrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        return handler(self._filter_request(request))

    async def awrap_model_call(self, request: ModelRequest, handler: Any) -> Any:
        return await handler(self._filter_request(request))

    def wrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        rejected = self._guard_tool_call(request)
        if rejected is not None:
            return rejected
        return handler(request)

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Any) -> Any:
        rejected = self._guard_tool_call(request)
        if rejected is not None:
            return rejected
        return await handler(request)


def create_tool_filtering(
    registry_path: str | Path,
    logger: logging.Logger | None = None,
) -> ToolRegistryFilteringMiddleware:
    return ToolRegistryFilteringMiddleware(registry_path, logger)


def _tool_name(tool: Any) -> str | None:
    if isinstance(tool, dict):
        if isinstance(tool.get("name"), str):
            return tool["name"]
        function = tool.get("function")
        if isinstance(function, dict) and isinstance(function.get("name"), str):
            return function["name"]
        return None
    return getattr(tool, "name", None)
