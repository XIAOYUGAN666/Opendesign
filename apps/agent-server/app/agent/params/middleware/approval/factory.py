from __future__ import annotations

import logging

from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.params.middleware.runtime_mcp import RuntimeMCPToolsMiddleware
from app.agent.params.model.environment import ModelEnvironment


def create_approval_middleware(
    *,
    registry_service: RuntimeMCPToolsMiddleware,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
) -> ApprovalPolicyMiddleware:
    return ApprovalPolicyMiddleware(
        registry_service=registry_service,
        model_environment=model_environment,
        logger=logger,
    )
