from __future__ import annotations

import logging
from typing import Any

from app.agent.params.context_schema import ModelId
from app.agent.params.middleware.missing_mcp_config import MissingMcpServerConfigMiddleware
from app.agent.params.middleware.runtime_model import RuntimeModelMiddleware
from app.settings import Settings


def create_middleware_param(
    *,
    configured_mcp_servers: set[str],
    models: dict[ModelId, Any],
    settings: Settings,
    logger: logging.Logger,
) -> list:
    return [
        MissingMcpServerConfigMiddleware(configured_mcp_servers),
        RuntimeModelMiddleware(models, settings, logger),
    ]
