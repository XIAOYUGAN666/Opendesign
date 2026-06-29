from __future__ import annotations

from app.agent.params.tools.mcp import load_mcp_tools
from app.agent.params.tools.native import create_native_tools


async def create_tools_param(mcp_server_config: dict[str, dict[str, str]]) -> list:
    native_tools = create_native_tools()
    mcp_tools = await load_mcp_tools(mcp_server_config)
    return [*native_tools, *mcp_tools]
