from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from src.infrastructure.auth.principals import (
    Principal,
    require_agent_principal,
    require_tauri_principal,
)
from src.interfaces.api.dependencies import get_workspace_service
from src.modules.workspaces.schemas import (
    RuntimeBindingView,
    WorkspaceDisplayView,
    WorkspaceFolderIntentCreate,
    WorkspaceFolderIntentSummary,
)
from src.modules.workspaces.service import WorkspaceService

router = APIRouter(prefix="/workspace-folder-intents", include_in_schema=False)


@router.post("", response_model=WorkspaceFolderIntentSummary, status_code=status.HTTP_201_CREATED)
async def create_workspace_folder_intent(
    request: WorkspaceFolderIntentCreate,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_tauri_principal)],
) -> WorkspaceFolderIntentSummary:
    del principal
    return await service.create_workspace_intent(request.selected_path)


agent_binding_router = APIRouter(prefix="/workspaces", include_in_schema=False)


tauri_workspace_router = APIRouter(prefix="/workspaces", include_in_schema=False)


@tauri_workspace_router.get(
    "/{workspace_id}/workspace-display", response_model=WorkspaceDisplayView
)
async def get_workspace_display(
    workspace_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_tauri_principal)],
) -> WorkspaceDisplayView:
    del principal
    return await service.display(workspace_id)


@agent_binding_router.get("/{workspace_id}/runtime-binding", response_model=RuntimeBindingView)
async def get_runtime_binding(
    workspace_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
    binding_version: int = Query(alias="bindingVersion", gt=0),
) -> RuntimeBindingView:
    del principal
    return await service.get_runtime_binding(workspace_id, binding_version)
