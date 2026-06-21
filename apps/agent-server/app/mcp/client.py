from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any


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
            async with MultiServerMCPClient({provider_id: dict(config)}) as client:
                tools.extend(await client.get_tools())
        except Exception as exc:
            failures.append(McpProviderFailure(provider_id, str(exc)))
    return tools, failures
