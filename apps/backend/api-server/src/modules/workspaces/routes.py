from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from src.infrastructure.auth.principals import Principal, require_public_principal
from src.interfaces.api.dependencies import get_workspace_service
from src.modules.workspaces.enums import WorkspaceKind
from src.modules.workspaces.schemas import (
    WorkspaceCreate,
    WorkspacePatch,
    WorkspaceRelink,
    WorkspaceView,
)
from src.modules.workspaces.service import WorkspaceService

router = APIRouter(
    prefix="/workspaces",
    tags=["workspaces"],
    dependencies=[Depends(require_public_principal)],
)


@router.post("", response_model=WorkspaceView, status_code=status.HTTP_201_CREATED)
async def create_workspace(
    request: WorkspaceCreate,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> WorkspaceView:
    del principal
    if request.kind is WorkspaceKind.MANAGED:
        return await service.create_managed(request)
    return await service.create_linked(request)


@router.get("", response_model=list[WorkspaceView])
async def list_workspaces(
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
    include_archived: bool = Query(default=False, alias="includeArchived"),
    include_unlisted: bool = Query(default=False, alias="includeUnlisted"),
) -> list[WorkspaceView]:
    del principal
    return await service.list(include_archived=include_archived, include_unlisted=include_unlisted)


@router.get("/{workspace_id}", response_model=WorkspaceView)
async def get_workspace(
    workspace_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> WorkspaceView:
    del principal
    return await service.get(workspace_id)


@router.patch("/{workspace_id}", response_model=WorkspaceView)
async def patch_workspace(
    workspace_id: UUID,
    request: WorkspacePatch,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> WorkspaceView:
    del principal
    return await service.patch(workspace_id, request)


@router.post("/{workspace_id}/relink", response_model=WorkspaceView)
async def relink_workspace(
    workspace_id: UUID,
    request: WorkspaceRelink,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> WorkspaceView:
    del principal
    return await service.relink(workspace_id, request)
