from __future__ import annotations

import logging
from typing import Any

from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.params.model.environment import ModelEnvironment


def create_approval_middleware(
    *,
    registry_service: Any | None = None,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
    workspace_scope: object | None = None,
) -> ApprovalPolicyMiddleware:
    return ApprovalPolicyMiddleware(
        registry_service=registry_service,
        model_environment=model_environment,
        logger=logger,
        workspace_scope=workspace_scope,
    )
