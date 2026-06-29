from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path
from typing import Any

from deepagents import create_deep_agent

from app.agent.params import assemble_agent_params
from app.agent.params.tools.mcp import read_mcp_server_config
from app.settings import load_settings


async def make_agent(config: dict[str, Any] | None = None) -> Any:
    settings = load_settings()
    config_path = Path(
        (config or {}).get("mcp_server_config_path")
        or os.getenv("OPENDESIGN_MCP_SERVER_CONFIG_PATH")
        or "mcp-server-config.json"
    )
    mcp_server_config = await asyncio.to_thread(read_mcp_server_config, config_path)
    params = await assemble_agent_params(
        settings=settings,
        mcp_server_config=mcp_server_config,
        logger=logging.getLogger("agent"),
    )
    return create_deep_agent(**params)
