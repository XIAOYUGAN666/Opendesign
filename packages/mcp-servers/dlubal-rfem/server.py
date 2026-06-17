from __future__ import annotations

import os

from mcp.server.fastmcp import FastMCP

from rfem.tools import get_active_model_info, run_calculation


PORT = int(os.environ.get("OPENDESIGN_RFEM_MCP_PORT", "8765"))
mcp = FastMCP(
    "dlubal-rfem",
    host="127.0.0.1",
    port=PORT,
    streamable_http_path="/mcp",
)


@mcp.tool(name="dlubal_rfem.get_active_model_info")
def mcp_get_active_model_info() -> dict:
    """Read active RFEM model metadata."""
    return dict(get_active_model_info())


@mcp.tool(name="dlubal_rfem.run_calculation")
def mcp_run_calculation() -> dict:
    """Run calculation on the active RFEM model."""
    return dict(run_calculation())


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
