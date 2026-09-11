from __future__ import annotations

import logging

from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
)

from app.agent.params.middleware.retry import (
    create_model_retry_middleware,
    create_tool_retry_middleware,
)
from app.agent.params.middleware.current_user_time import (
    create_current_user_time_middleware,
)
from app.agent.params.middleware.approval.factory import create_approval_middleware
from app.agent.params.middleware.runtime import (
    RuntimeMCPToolsMiddleware,
    create_runtime_model_middleware,
    create_runtime_tool_selection_middleware,
)
from app.agent.params.model.environment import ModelEnvironment

_MAX_MODEL_CALLS_PER_RUN = 24
_MAX_SUBAGENT_DELEGATIONS_PER_RUN = 1


def create_middleware_param(
    *,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
    include_runtime_mcp: bool = True,
) -> list:
    runtime_mcp = RuntimeMCPToolsMiddleware(logger=logger) if include_runtime_mcp else None
    middleware = [
        create_runtime_tool_selection_middleware(),
        # A task tool invokes a Deep Agents subagent. One delegation is enough for
        # the current single-researcher setup; additional attempts return a
        # ToolMessage so the parent can produce a response instead of looping.
        ToolCallLimitMiddleware(
            tool_name="task",
            run_limit=_MAX_SUBAGENT_DELEGATIONS_PER_RUN,
            exit_behavior="continue",
        ),
        create_tool_retry_middleware(),
        create_runtime_model_middleware(model_environment, logger),
        create_model_retry_middleware(),
        # Final circuit breaker: ending emits an AI message and lets the LangGraph
        # stream complete when provider failures would otherwise cause a loop.
        ModelCallLimitMiddleware(
            run_limit=_MAX_MODEL_CALLS_PER_RUN,
            exit_behavior="end",
        ),
        create_current_user_time_middleware(),
    ]
    if runtime_mcp is not None:
        middleware.insert(1, runtime_mcp)
        middleware.insert(
            4,
            create_approval_middleware(
                registry_service=runtime_mcp,
                model_environment=model_environment,
                logger=logger,
            ),
        )
    return middleware
