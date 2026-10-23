from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response, status

from src.infrastructure.auth.principals import (
    Principal,
    require_agent_principal,
    require_tauri_principal,
)
from src.interfaces.api.dependencies import get_workspace_service
from src.modules.common.exceptions import WorkspaceChangeContentInvalid
from src.modules.workspaces.schemas import (
    RuntimeBindingView,
    WorkspaceDisplayView,
    WorkspaceFolderIntentCreate,
    WorkspaceFolderIntentSummary,
)
from src.modules.workspaces.service import WorkspaceService
from src.modules.workspaces.sync_schemas import (
    WorkspaceChangeSetCreate,
    WorkspaceChangeSetView,
    WorkspaceRunLeaseAcquire,
    WorkspaceRunLeaseHeartbeat,
    WorkspaceRunLeaseView,
    WorkspaceSnapshotEntryCollection,
    WorkspaceSnapshotView,
    WorkspaceTaskCommit,
    WorkspaceTaskDraftAbandon,
    WorkspaceTaskDraftAbandonView,
    WorkspaceTaskDraftView,
    WorkspaceTaskFileCollection,
    WorkspaceTaskOpen,
    WorkspaceTaskOverlayStageCreate,
    WorkspaceTaskOverlayStageView,
    WorkspaceTaskRefresh,
    WorkspaceTaskView,
    WorkspaceUnresolvedLeaseView,
)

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
agent_workspace_router = APIRouter(include_in_schema=False)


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


@agent_binding_router.post(
    "/{workspace_id}/workspace-tasks",
    response_model=WorkspaceTaskView,
    status_code=status.HTTP_201_CREATED,
)
async def open_workspace_task(
    workspace_id: UUID,
    request: WorkspaceTaskOpen,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceTaskView:
    del principal
    return await service.open_workspace_task(workspace_id, request)


@agent_workspace_router.get(
    "/workspace-tasks/{task_id}",
    response_model=WorkspaceTaskView,
)
async def get_workspace_task(
    task_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceTaskView:
    del principal
    return await service.get_workspace_task(task_id)


@agent_workspace_router.get(
    "/workspace-tasks/{task_id}/drafts/{logical_run_id}/{interrupt_id}",
    response_model=WorkspaceTaskDraftView,
)
async def get_workspace_task_draft(
    task_id: UUID,
    logical_run_id: UUID,
    interrupt_id: str,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceTaskDraftView:
    del principal
    return await service.get_workspace_task_draft(task_id, logical_run_id, interrupt_id)


@agent_workspace_router.post(
    "/workspace-tasks/{task_id}/drafts/abandon",
    response_model=WorkspaceTaskDraftAbandonView,
)
async def abandon_workspace_task_draft(
    task_id: UUID,
    request: WorkspaceTaskDraftAbandon,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceTaskDraftAbandonView:
    del principal
    return await service.abandon_workspace_task_draft(task_id, request)


@agent_workspace_router.post(
    "/workspace-tasks/{task_id}/refresh",
    response_model=WorkspaceTaskView,
)
async def refresh_workspace_task(
    task_id: UUID,
    request: WorkspaceTaskRefresh,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceTaskView:
    del principal
    return await service.refresh_workspace_task(task_id, request)


@agent_workspace_router.get(
    "/workspace-tasks/{task_id}/files",
    response_model=WorkspaceTaskFileCollection,
)
async def list_workspace_task_files(
    task_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
    cursor: int | None = Query(default=None, ge=0),
) -> WorkspaceTaskFileCollection:
    del principal
    return await service.list_workspace_task_files(task_id, cursor)


@agent_workspace_router.get("/workspace-tasks/{task_id}/files/{entry_id}")
async def read_workspace_task_file(
    task_id: UUID,
    entry_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> Response:
    del principal
    content, size_bytes, sha256 = await service.read_workspace_task_file(task_id, entry_id)
    return Response(
        content=content,
        media_type="application/octet-stream",
        headers={
            "Content-Length": str(size_bytes),
            "ETag": f'"{sha256}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@agent_workspace_router.post(
    "/workspace-tasks/{task_id}/overlay-stages",
    response_model=WorkspaceTaskOverlayStageView,
    status_code=status.HTTP_201_CREATED,
)
async def stage_workspace_task_overlay(
    task_id: UUID,
    request: WorkspaceTaskOverlayStageCreate,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceTaskOverlayStageView:
    del principal
    return await service.stage_task_overlay(task_id, request)


@agent_workspace_router.put(
    "/workspace-tasks/{task_id}/overlay-stages/{stage_id}/contents/{operation_id}",
    response_model=WorkspaceTaskOverlayStageView,
)
async def upload_workspace_task_overlay_content(
    task_id: UUID,
    stage_id: UUID,
    operation_id: UUID,
    request: Request,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceTaskOverlayStageView:
    del principal
    try:
        content_length = int(request.headers["content-length"])
    except (KeyError, ValueError) as error:
        raise WorkspaceChangeContentInvalid() from error
    if content_length < 0:
        raise WorkspaceChangeContentInvalid()
    return await service.upload_task_overlay_content(
        task_id,
        stage_id,
        operation_id,
        request.stream(),
        content_length,
    )


@agent_workspace_router.post(
    "/workspace-tasks/{task_id}/overlay-stages/{stage_id}/seal",
    response_model=WorkspaceTaskView,
)
async def seal_workspace_task_overlay(
    task_id: UUID,
    stage_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceTaskView:
    del principal
    return await service.seal_task_overlay(task_id, stage_id)


@agent_workspace_router.post(
    "/workspace-tasks/{task_id}/commit",
    response_model=WorkspaceChangeSetView | None,
)
async def commit_workspace_task(
    task_id: UUID,
    request: WorkspaceTaskCommit,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceChangeSetView | None:
    del principal
    return await service.commit_workspace_task(task_id, request)


@agent_binding_router.post(
    "/{workspace_id}/workspace-run-leases",
    response_model=WorkspaceRunLeaseView,
    status_code=status.HTTP_201_CREATED,
)
async def acquire_workspace_run_lease(
    workspace_id: UUID,
    request: WorkspaceRunLeaseAcquire,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceRunLeaseView:
    del principal
    return await service.acquire_workspace_run_lease(workspace_id, request)


@agent_workspace_router.post(
    "/workspace-run-leases/{lease_id}/heartbeat",
    response_model=WorkspaceRunLeaseView,
)
async def heartbeat_workspace_run_lease(
    lease_id: UUID,
    request: WorkspaceRunLeaseHeartbeat,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceRunLeaseView:
    del principal
    return await service.heartbeat_workspace_run_lease(lease_id, request)


@agent_workspace_router.post(
    "/workspace-run-leases/{lease_id}/complete",
    response_model=WorkspaceRunLeaseView,
)
async def complete_workspace_run_lease(
    lease_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceRunLeaseView:
    del principal
    return await service.complete_workspace_run_lease(lease_id)


@agent_workspace_router.post(
    "/workspace-run-leases/{lease_id}/interrupt",
    response_model=WorkspaceRunLeaseView,
)
async def interrupt_workspace_run_lease(
    lease_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceRunLeaseView:
    del principal
    return await service.interrupt_workspace_run_lease(lease_id)


@agent_workspace_router.post(
    "/workspace-run-leases/{lease_id}/abort",
    response_model=WorkspaceRunLeaseView,
)
async def abort_workspace_run_lease(
    lease_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceRunLeaseView:
    del principal
    return await service.abort_workspace_run_lease(lease_id)


@agent_workspace_router.post(
    "/workspace-run-leases/{lease_id}/snapshots",
    response_model=WorkspaceSnapshotView,
    status_code=status.HTTP_201_CREATED,
)
async def create_workspace_snapshot(
    lease_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceSnapshotView:
    del principal
    return await service.capture_snapshot_for_lease(lease_id)


@agent_workspace_router.post(
    "/workspace-run-leases/{lease_id}/changesets",
    response_model=WorkspaceChangeSetView,
    status_code=status.HTTP_201_CREATED,
)
async def stage_workspace_changeset(
    lease_id: UUID,
    changeset: WorkspaceChangeSetCreate,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceChangeSetView:
    del principal
    return await service.stage_workspace_changeset(lease_id, changeset)


@agent_workspace_router.put(
    "/workspace-changesets/{changeset_id}/contents/{operation_id}",
    response_model=WorkspaceChangeSetView,
)
async def upload_workspace_changeset_content(
    changeset_id: UUID,
    operation_id: UUID,
    request: Request,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceChangeSetView:
    del principal
    try:
        content_length = int(request.headers["content-length"])
    except (KeyError, ValueError) as error:
        raise WorkspaceChangeContentInvalid() from error
    if content_length < 0:
        raise WorkspaceChangeContentInvalid()
    return await service.upload_workspace_changeset_content(
        changeset_id,
        operation_id,
        request.stream(),
        content_length,
    )


@agent_workspace_router.post(
    "/workspace-changesets/{changeset_id}/apply",
    response_model=WorkspaceChangeSetView,
)
async def apply_workspace_changeset(
    changeset_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceChangeSetView:
    del principal
    return await service.apply_workspace_changeset(changeset_id)


@agent_workspace_router.post(
    "/workspace-changesets/{changeset_id}/abandon",
    response_model=WorkspaceChangeSetView,
)
async def abandon_workspace_changeset(
    changeset_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceChangeSetView:
    del principal
    return await service.abandon_workspace_changeset(changeset_id)


@agent_workspace_router.post(
    "/workspace-changesets/{changeset_id}/recover",
    response_model=WorkspaceChangeSetView,
)
async def recover_workspace_changeset(
    changeset_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceChangeSetView:
    del principal
    return await service.recover_workspace_changeset(changeset_id)


@agent_workspace_router.get("/workspace-changesets/{changeset_id}/export")
async def export_workspace_changeset(
    changeset_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> Response:
    del principal
    content, filename = await service.export_workspace_changeset(changeset_id)
    return Response(
        content=content,
        media_type="application/zip",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(content)),
            "X-Content-Type-Options": "nosniff",
        },
    )


@agent_workspace_router.get(
    "/workspace-snapshots/{snapshot_id}/files",
    response_model=WorkspaceSnapshotEntryCollection,
)
async def list_workspace_snapshot_entries(
    snapshot_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
    cursor: int | None = Query(default=None, ge=0),
) -> WorkspaceSnapshotEntryCollection:
    del principal
    return await service.list_workspace_snapshot_entries(snapshot_id, cursor)


@agent_workspace_router.get("/workspace-snapshots/{snapshot_id}/files/{entry_id}")
async def read_workspace_snapshot_entry(
    snapshot_id: UUID,
    entry_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> Response:
    del principal
    content, size_bytes, sha256 = await service.read_workspace_snapshot_entry(snapshot_id, entry_id)
    return Response(
        content=content,
        media_type="application/octet-stream",
        headers={
            "Content-Length": str(size_bytes),
            "ETag": f'"{sha256}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@agent_workspace_router.get(
    "/workspace-run-leases/unresolved",
    response_model=list[WorkspaceUnresolvedLeaseView],
)
async def list_unresolved_workspace_run_leases(
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
    workspace_id: Annotated[UUID | None, Query(alias="workspaceId")] = None,
    thread_id: Annotated[UUID | None, Query(alias="threadId")] = None,
) -> list[WorkspaceUnresolvedLeaseView]:
    del principal
    return await service.list_unresolved_workspace_run_leases(
        workspace_id=workspace_id,
        thread_id=thread_id,
    )


@agent_workspace_router.get(
    "/workspace-run-leases/{lease_id}",
    response_model=WorkspaceRunLeaseView,
)
async def get_workspace_run_lease(
    lease_id: UUID,
    service: Annotated[WorkspaceService, Depends(get_workspace_service)],
    principal: Annotated[Principal, Depends(require_agent_principal)],
) -> WorkspaceRunLeaseView:
    del principal
    return await service.get_workspace_run_lease(lease_id)
