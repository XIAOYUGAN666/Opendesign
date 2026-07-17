from __future__ import annotations

import logging

from app.agent.params.middleware.retry import (
    create_model_retry_middleware,
    create_tool_retry_middleware,
)
from app.agent.params.middleware.current_user_time import (
    create_current_user_time_middleware,
)
from app.agent.params.middleware.runtime_mcp import RuntimeMCPToolsMiddleware
from app.agent.params.middleware.runtime_model import create_runtime_model_middleware
from app.agent.params.middleware.runtime_tools import (
    create_runtime_tool_selection_middleware,
)
from app.agent.params.model.environment import ModelEnvironment


def create_middleware_param(
    *,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
) -> list:
    return [
        create_runtime_tool_selection_middleware(),
        RuntimeMCPToolsMiddleware(logger=logger),
        create_tool_retry_middleware(),
        create_runtime_model_middleware(model_environment, logger),
        create_model_retry_middleware(),
        create_current_user_time_middleware(),
    ]
