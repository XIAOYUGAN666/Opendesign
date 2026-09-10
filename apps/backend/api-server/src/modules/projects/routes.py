from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, status

from src.infrastructure.auth.principals import Principal, require_public_principal
from src.interfaces.api.dependencies import get_project_service
from src.modules.projects.enums import ProjectKind
from src.modules.projects.schemas import ProjectCreate, ProjectPatch, ProjectRelink, ProjectView
from src.modules.projects.service import ProjectService

router = APIRouter(
    prefix="/projects",
    tags=["projects"],
    dependencies=[Depends(require_public_principal)],
)


@router.post("", response_model=ProjectView, status_code=status.HTTP_201_CREATED)
async def create_project(
    request: ProjectCreate,
    service: Annotated[ProjectService, Depends(get_project_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> ProjectView:
    del principal
    if request.kind is ProjectKind.MANAGED:
        return await service.create_managed(request)
    return await service.create_linked(request)


@router.get("", response_model=list[ProjectView])
async def list_projects(
    service: Annotated[ProjectService, Depends(get_project_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
    include_archived: bool = Query(default=False, alias="includeArchived"),
) -> list[ProjectView]:
    del principal
    return await service.list(include_archived=include_archived)


@router.get("/{project_id}", response_model=ProjectView)
async def get_project(
    project_id: UUID,
    service: Annotated[ProjectService, Depends(get_project_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> ProjectView:
    del principal
    return await service.get(project_id)


@router.patch("/{project_id}", response_model=ProjectView)
async def patch_project(
    project_id: UUID,
    request: ProjectPatch,
    service: Annotated[ProjectService, Depends(get_project_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> ProjectView:
    del principal
    return await service.patch(project_id, request)


@router.post("/{project_id}/relink", response_model=ProjectView)
async def relink_project(
    project_id: UUID,
    request: ProjectRelink,
    service: Annotated[ProjectService, Depends(get_project_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> ProjectView:
    del principal
    return await service.relink(project_id, request)
