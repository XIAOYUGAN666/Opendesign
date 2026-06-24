from __future__ import annotations

import inspect
from contextlib import AsyncExitStack
from dataclasses import dataclass
from typing import Any, Literal

from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_mcp_adapters.tools import load_mcp_tools

from app.mcp.client import McpProviderFailure
from app.tool_registry.schema import ToolProviderSnapshot


@dataclass
class _StatefulProviderSession:
    provider_id: str
    endpoint: str
    runtime_revision: int
    client: MultiServerMCPClient
    stack: AsyncExitStack
    tools: list[Any]


@dataclass(frozen=True)
class McpRuntimeProviderSpec:
    providerId: str
    endpoint: str
    sessionMode: Literal["stateful", "stateless"] = "stateful"
    runtimeRevision: int = 0


class McpSessionManager:
    def __init__(self) -> None:
        self._stateful_sessions: dict[str, _StatefulProviderSession] = {}

    async def load_tools(
        self,
        providers: list[ToolProviderSnapshot],
    ) -> tuple[list[Any], list[McpProviderFailure]]:
        specs = [
            McpRuntimeProviderSpec(
                providerId=provider.id,
                endpoint=str(provider.endpoint),
                sessionMode=provider.session_mode,
                runtimeRevision=0,
            )
            for provider in providers
            if provider.endpoint is not None
        ]
        return await self.load_runtime_tools(specs)

    async def load_runtime_tools(
        self,
        providers: list[Any],
    ) -> tuple[list[Any], list[McpProviderFailure]]:
        tools: list[Any] = []
        failures: list[McpProviderFailure] = []
        active_stateful_ids = {
            _provider_id(provider)
            for provider in providers
            if _session_mode(provider) == "stateful"
        }

        for provider_id in list(self._stateful_sessions):
            if provider_id not in active_stateful_ids:
                await self._close_provider(provider_id)

        for provider in providers:
            if _endpoint(provider) is None:
                continue
            try:
                if _session_mode(provider) == "stateful":
                    tools.extend(await self._load_stateful_provider_tools(provider))
                else:
                    tools.extend(await self._load_stateless_provider_tools(provider))
            except Exception as exc:
                provider_id = _provider_id(provider)
                failures.append(McpProviderFailure(provider_id, str(exc)))
                await self._close_provider(provider_id)

        return tools, failures

    async def aclose(self) -> None:
        for provider_id in list(self._stateful_sessions):
            await self._close_provider(provider_id)

    async def _load_stateless_provider_tools(
        self,
        provider: Any,
    ) -> list[Any]:
        client = MultiServerMCPClient({_provider_id(provider): _provider_config(provider)})
        return await client.get_tools()

    async def _load_stateful_provider_tools(
        self,
        provider: Any,
    ) -> list[Any]:
        provider_id = _provider_id(provider)
        endpoint = str(_endpoint(provider))
        runtime_revision = _runtime_revision(provider)
        existing = self._stateful_sessions.get(provider_id)
        if (
            existing is not None
            and existing.endpoint == endpoint
            and existing.runtime_revision == runtime_revision
        ):
            return existing.tools
        if existing is not None:
            await self._close_provider(provider_id)

        client = MultiServerMCPClient({provider_id: _provider_config(provider)})
        stack = AsyncExitStack()
        session = await stack.enter_async_context(client.session(provider_id))
        maybe_tools = load_mcp_tools(session)
        tools = await maybe_tools if inspect.isawaitable(maybe_tools) else maybe_tools
        self._stateful_sessions[provider_id] = _StatefulProviderSession(
            provider_id=provider_id,
            endpoint=endpoint,
            runtime_revision=runtime_revision,
            client=client,
            stack=stack,
            tools=list(tools),
        )
        return list(tools)

    async def _close_provider(self, provider_id: str) -> None:
        existing = self._stateful_sessions.pop(provider_id, None)
        if existing is not None:
            await existing.stack.aclose()


def _provider_config(provider: Any) -> dict[str, str]:
    endpoint = _endpoint(provider)
    if endpoint is None:
        raise ValueError(f"MCP provider has no endpoint: {_provider_id(provider)}")
    return {
        "transport": "http",
        "url": str(endpoint),
    }


def _provider_id(provider: Any) -> str:
    return str(
        getattr(provider, "providerId", None)
        or getattr(provider, "provider_id", None)
        or getattr(provider, "id", "")
    )


def _endpoint(provider: Any) -> str | None:
    value = getattr(provider, "endpoint", None)
    return str(value) if value is not None else None


def _session_mode(provider: Any) -> str:
    return str(
        getattr(provider, "sessionMode", None)
        or getattr(provider, "session_mode", None)
        or "stateful"
    )


def _runtime_revision(provider: Any) -> int:
    value = (
        getattr(provider, "runtimeRevision", None)
        if hasattr(provider, "runtimeRevision")
        else getattr(provider, "runtime_revision", 0)
    )
    return int(value or 0)
