from __future__ import annotations

import logging

from app.agent.params.middleware.missing_mcp_config import MissingMcpServerConfigMiddleware
from app.agent.params.middleware.runtime_mcp import RuntimeMCPToolsMiddleware
from app.agent.params.middleware.runtime_model import create_runtime_model_middleware
from app.agent.params.middleware.runtime_tools import (
    create_runtime_tool_selection_middleware,
)
from app.agent.params.model.environment import ModelEnvironment


def create_middleware_param(
    *,
    configured_mcp_servers: set[str],
    model_environment: ModelEnvironment,
    logger: logging.Logger,
) -> list:
    return [
        MissingMcpServerConfigMiddleware(configured_mcp_servers),
        create_runtime_tool_selection_middleware(),
        RuntimeMCPToolsMiddleware(logger=logger),
        create_runtime_model_middleware(model_environment, logger),
    ]
