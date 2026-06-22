from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from app.tool_registry.schema import ToolProviderSnapshot


@dataclass(frozen=True)
class McpProviderFailure:
    provider_id: str
    error: str


async def load_mcp_tools(
    server_config: Mapping[str, Mapping[str, Any]],
) -> tuple[list[Any], list[McpProviderFailure]]:
    if not server_config:
        return [], []

    from langchain_mcp_adapters.client import MultiServerMCPClient

    tools: list[Any] = []
    failures: list[McpProviderFailure] = []
    for provider_id, config in server_config.items():
        try:
            client = MultiServerMCPClient({provider_id: dict(config)})
            tools.extend(await client.get_tools())
        except Exception as exc:
            failures.append(McpProviderFailure(provider_id, str(exc)))
    return tools, failures


_DEFAULT_SESSION_MANAGER: Any | None = None


async def load_mcp_tools_for_providers(
    providers: list[ToolProviderSnapshot],
) -> tuple[list[Any], list[McpProviderFailure]]:
    global _DEFAULT_SESSION_MANAGER
    if not providers:
        return [], []
    if _DEFAULT_SESSION_MANAGER is None:
        from app.mcp.session_manager import McpSessionManager

        _DEFAULT_SESSION_MANAGER = McpSessionManager()
    return await _DEFAULT_SESSION_MANAGER.load_tools(providers)
