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
from src.modules.projects.enums import ProjectKind
from src.modules.projects.schemas import (
    ProjectView,
    RuntimeBindingView,
    SystemProjectEnsure,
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


system_project_router = APIRouter(prefix="/projects", include_in_schema=False)


@system_project_router.put(
    "/legacy-default", response_model=ProjectView, status_code=status.HTTP_200_OK
)
async def ensure_legacy_default_project(
    request: SystemProjectEnsure,
    service: Annotated[ProjectService, Depends(get_project_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> ProjectView:
    del principal
    if request.workspace_kind is not ProjectKind.MANAGED:
        raise ValueError("legacy-default requires a managed workspace")
    return await service.ensure_system_project(
        system_key="legacy-default",
        display_name=request.display_name,
        workspace_kind=request.workspace_kind,
    )


@system_project_router.get("/{project_id}/runtime-binding", response_model=RuntimeBindingView)
async def get_runtime_binding(
    project_id: UUID,
    service: Annotated[ProjectService, Depends(get_project_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
    binding_version: int = Query(alias="bindingVersion", gt=0),
) -> RuntimeBindingView:
    del principal
    return await service.get_runtime_binding(project_id, binding_version)
