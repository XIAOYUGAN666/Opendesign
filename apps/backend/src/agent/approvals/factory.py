from __future__ import annotations

import logging
from typing import Any

from src.agent.approvals.middleware import ApprovalPolicyMiddleware
from src.agent.models.environment import ModelEnvironment
from src.agent.subagents.collaboration.tasks import TaskRepository


def create_approval_middleware(
    *,
    registry_service: Any | None = None,
    model_environment: ModelEnvironment,
    logger: logging.Logger,
    workspace_scope: object | None = None,
    collaboration: TaskRepository | None = None,
) -> ApprovalPolicyMiddleware:
    return ApprovalPolicyMiddleware(
        registry_service=registry_service,
        model_environment=model_environment,
        logger=logger,
        workspace_scope=workspace_scope,
        collaboration=collaboration,
    )
