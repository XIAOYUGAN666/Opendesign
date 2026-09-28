from collections.abc import Iterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import StreamingResponse

from src.infrastructure.auth.principals import require_agent_principal
from src.interfaces.api.dependencies import get_attachment_extraction, get_attachment_service
from src.modules.attachments.exceptions import AttachmentNotFound
from src.modules.attachments.extraction import ExtractionService
from src.modules.attachments.routes import content_response
from src.modules.attachments.schemas import (
    AttachmentDirectory,
    AttachmentScope,
    AttachmentView,
    ExtractionView,
    ScopedClaimRequest,
    ScopedUploadRequest,
)
from src.modules.attachments.service import AttachmentService

router = APIRouter(
    prefix="/attachments",
    tags=["attachments-internal"],
    include_in_schema=False,
    dependencies=[Depends(require_agent_principal)],
)
Service = Annotated[AttachmentService, Depends(get_attachment_service)]
Extraction = Annotated[ExtractionService, Depends(get_attachment_extraction)]


def requested_scope(
    workspace_id: Annotated[UUID, Query(alias="workspaceId")],
    workspace_binding_version: Annotated[int, Query(alias="workspaceBindingVersion", ge=1)],
    thread_id: Annotated[UUID, Query(alias="threadId")],
) -> AttachmentScope:
    return AttachmentScope(
        workspace_id=workspace_id,
        workspace_binding_version=workspace_binding_version,
        thread_id=thread_id,
    )


Scope = Annotated[AttachmentScope, Depends(requested_scope)]


@router.post("/uploads", response_model=AttachmentView, status_code=201)
async def create_upload(body: ScopedUploadRequest, service: Service) -> AttachmentView:
    return await service.create_upload(body.scope, body.upload)


@router.post("/claims", response_model=AttachmentDirectory)
async def claim(body: ScopedClaimRequest, service: Service) -> AttachmentDirectory:
    return await service.claim(body.scope, body.claim)


@router.get("/directory", response_model=AttachmentDirectory)
async def directory(scope: Scope, service: Service) -> AttachmentDirectory:
    return await service.directory(scope)


@router.get("/{attachment_id}", response_model=AttachmentView)
async def metadata(attachment_id: UUID, scope: Scope, service: Service) -> AttachmentView:
    return await service.get(attachment_id, scope)


@router.get("/{attachment_id}/content")
async def content(attachment_id: UUID, scope: Scope, service: Service) -> StreamingResponse:
    return content_response(*(await service.open_content(attachment_id, scope)))


@router.post("/{attachment_id}/extractions", response_model=ExtractionView)
async def ensure_extraction(
    attachment_id: UUID, scope: Scope, service: Extraction
) -> ExtractionView:
    return await service.ensure(scope, attachment_id)


@router.get("/{attachment_id}/extractions/{extraction_id}", response_model=ExtractionView)
async def extraction_metadata(
    attachment_id: UUID, extraction_id: UUID, scope: Scope, service: Extraction
) -> ExtractionView:
    result = await service.get(scope, extraction_id)
    if result.attachment_id != attachment_id:
        raise AttachmentNotFound()
    return result


@router.get("/{attachment_id}/extractions/{extraction_id}/content")
async def extraction_content(
    attachment_id: UUID, extraction_id: UUID, scope: Scope, service: Extraction
) -> StreamingResponse:
    await extraction_metadata(attachment_id, extraction_id, scope, service)
    stream = await service.open_content(scope, extraction_id)

    def chunks() -> Iterator[bytes]:
        with stream:
            while chunk := stream.read(65536):
                yield chunk

    return StreamingResponse(
        chunks(),
        media_type="text/markdown; charset=utf-8",
        headers={"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
    )
