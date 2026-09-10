from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from src.infrastructure.auth.principals import (
    Principal,
    require_agent_principal,
    require_tauri_principal,
)
from src.interfaces.api.dependencies import get_project_service
from src.modules.projects.schemas import (
    RuntimeBindingView,
    WorkspaceFolderIntentCreate,
    WorkspaceFolderIntentSummary,
)
from src.modules.projects.service import ProjectService

router = APIRouter(prefix="/workspace-folder-intents", include_in_schema=False)


@router.post("", response_model=WorkspaceFolderIntentSummary, status_code=status.HTTP_201_CREATED)
async def create_workspace_folder_intent(
    request: WorkspaceFolderIntentCreate,
    service: Annotated[ProjectService, Depends(get_project_service)],
    principal: Annotated[Principal, Depends(require_tauri_principal)],
) -> WorkspaceFolderIntentSummary:
    del principal
    return await service.create_workspace_intent(request.selected_path)


agent_project_router = APIRouter(prefix="/projects", include_in_schema=False)


@agent_project_router.get("/{project_id}/runtime-binding", response_model=RuntimeBindingView)
async def get_runtime_binding(
    project_id: UUID,
    service: Annotated[ProjectService, Depends(get_project_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
    binding_version: int = Query(alias="bindingVersion", gt=0),
) -> RuntimeBindingView:
    del principal
    return await service.get_runtime_binding(project_id, binding_version)
