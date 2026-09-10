from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from fastapi import Request
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.modules.common.exceptions import ApiContractViolation
from src.modules.projects.service import ProjectService


def get_project_service(request: Request) -> ProjectService:
    session_factory = getattr(request.app.state, "session_factory", None)
    data_dir = getattr(request.app.state, "api_server_data_dir", None)
    workspace_intent_ttl_seconds = getattr(request.app.state, "workspace_intent_ttl_seconds", None)
    if (
        not isinstance(session_factory, async_sessionmaker)
        or not isinstance(data_dir, Path)
        or not isinstance(workspace_intent_ttl_seconds, int)
    ):
        raise ApiContractViolation()
    return ProjectService(
        session_factory,
        data_dir,
        workspace_intent_ttl=timedelta(seconds=workspace_intent_ttl_seconds),
    )
