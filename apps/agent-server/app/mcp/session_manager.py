from __future__ import annotations

import inspect
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

from app.mcp.client import McpProviderFailure
from app.tool_registry.schema import ToolProviderSnapshot


@dataclass
class _StatefulProviderSession:
    provider_id: str
    endpoint: str
    client: MultiServerMCPClient
    stack: AsyncExitStack
    tools: list[Any]


class McpSessionManager:
    def __init__(self) -> None:
        self._stateful_sessions: dict[str, _StatefulProviderSession] = {}

    async def load_tools(
        self,
        providers: list[ToolProviderSnapshot],
    ) -> tuple[list[Any], list[McpProviderFailure]]:
        tools: list[Any] = []
        failures: list[McpProviderFailure] = []
        active_stateful_ids = {
            provider.id for provider in providers if provider.session_mode == "stateful"
        }

        for provider_id in list(self._stateful_sessions):
            if provider_id not in active_stateful_ids:
                await self._close_provider(provider_id)

        for provider in providers:
            if provider.endpoint is None:
                continue
            try:
                if provider.session_mode == "stateful":
                    tools.extend(await self._load_stateful_provider_tools(provider))
                else:
                    tools.extend(await self._load_stateless_provider_tools(provider))
            except Exception as exc:
                failures.append(McpProviderFailure(provider.id, str(exc)))
                await self._close_provider(provider.id)

        return tools, failures

    async def aclose(self) -> None:
        for provider_id in list(self._stateful_sessions):
            await self._close_provider(provider_id)

    async def _load_stateless_provider_tools(
        self,
        provider: ToolProviderSnapshot,
    ) -> list[Any]:
        client = MultiServerMCPClient({provider.id: _provider_config(provider)})
        return await client.get_tools()

    async def _load_stateful_provider_tools(
        self,
        provider: ToolProviderSnapshot,
    ) -> list[Any]:
        endpoint = str(provider.endpoint)
        existing = self._stateful_sessions.get(provider.id)
        if existing is not None and existing.endpoint == endpoint:
            return existing.tools
        if existing is not None:
            await self._close_provider(provider.id)

        client = MultiServerMCPClient({provider.id: _provider_config(provider)})
        stack = AsyncExitStack()
        session = await stack.enter_async_context(client.session(provider.id))
        maybe_tools = load_mcp_tools(session)
        tools = await maybe_tools if inspect.isawaitable(maybe_tools) else maybe_tools
        self._stateful_sessions[provider.id] = _StatefulProviderSession(
            provider_id=provider.id,
            endpoint=endpoint,
            client=client,
            stack=stack,
            tools=list(tools),
        )
        return list(tools)

    async def _close_provider(self, provider_id: str) -> None:
        existing = self._stateful_sessions.pop(provider_id, None)
        if existing is not None:
            await existing.stack.aclose()


def _provider_config(provider: ToolProviderSnapshot) -> dict[str, str]:
    if provider.endpoint is None:
        raise ValueError(f"MCP provider has no endpoint: {provider.id}")
    return {
        "transport": "http",
        "url": str(provider.endpoint),
    }
