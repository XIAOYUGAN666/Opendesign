from __future__ import annotations

from collections.abc import Mapping
from typing import Any


async def load_mcp_tools(server_config: Mapping[str, Mapping[str, Any]]) -> list[Any]:
    if not server_config:
        return []

    from langchain_mcp_adapters.client import MultiServerMCPClient

    async with MultiServerMCPClient(dict(server_config)) as client:
        return await client.get_tools()
