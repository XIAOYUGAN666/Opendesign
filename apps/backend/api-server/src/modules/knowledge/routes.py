from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query, status

from src.infrastructure.auth.principals import Principal, require_public_principal
from src.interfaces.api.dependencies import get_knowledge_service
from src.modules.knowledge.schemas import (
    DeletionView,
    EmptyKnowledgeCommand,
    KnowledgeBaseCreate,
    KnowledgeBaseDetailView,
    KnowledgeBasePatch,
    KnowledgeBaseView,
    KnowledgeDocumentDetailView,
    KnowledgeDocumentVersionView,
    KnowledgeDocumentView,
    KnowledgeIngestionPolicyView,
    KnowledgeIngestionView,
    UrlIngestionRequest,
)
from src.modules.knowledge.service import KnowledgeService

router = APIRouter(tags=["knowledge"], dependencies=[Depends(require_public_principal)])


@router.get("/knowledge-ingestion-policy", response_model=KnowledgeIngestionPolicyView)
async def get_ingestion_policy(
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> KnowledgeIngestionPolicyView:
    del principal
    return service.get_ingestion_policy()


@router.post(
    "/knowledge-bases", response_model=KnowledgeBaseView, status_code=status.HTTP_201_CREATED
)
async def create_knowledge_base(
    request: KnowledgeBaseCreate,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> KnowledgeBaseView:
    del principal
    return await service.create_base(request)


@router.get("/knowledge-bases", response_model=list[KnowledgeBaseView])
async def list_knowledge_bases(
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
    include_deleting: bool = Query(default=False, alias="includeDeleting"),
) -> list[KnowledgeBaseView]:
    del principal
    return await service.list_bases(include_deleting=include_deleting)


@router.get("/knowledge-bases/{knowledge_base_id}", response_model=KnowledgeBaseDetailView)
async def get_knowledge_base(
    knowledge_base_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> KnowledgeBaseDetailView:
    del principal
    return await service.get_base(knowledge_base_id)


@router.patch("/knowledge-bases/{knowledge_base_id}", response_model=KnowledgeBaseView)
async def patch_knowledge_base(
    knowledge_base_id: UUID,
    request: KnowledgeBasePatch,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> KnowledgeBaseView:
    del principal
    return await service.patch_base(knowledge_base_id, request)


@router.delete("/knowledge-bases/{knowledge_base_id}", response_model=DeletionView)
async def delete_knowledge_base(
    knowledge_base_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> DeletionView:
    del principal
    return await service.delete_base(knowledge_base_id)


@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents", response_model=list[KnowledgeDocumentView]
)
async def list_knowledge_documents(
    knowledge_base_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> list[KnowledgeDocumentView]:
    del principal
    return await service.list_documents(knowledge_base_id)


@router.get(
    "/knowledge-bases/{knowledge_base_id}/ingestions",
    response_model=list[KnowledgeIngestionView],
)
async def list_recoverable_knowledge_ingestions(
    knowledge_base_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> list[KnowledgeIngestionView]:
    del principal
    return await service.list_recoverable_ingestions(knowledge_base_id)


@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}",
    response_model=KnowledgeDocumentDetailView,
)
async def get_knowledge_document(
    knowledge_base_id: UUID,
    document_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> KnowledgeDocumentDetailView:
    del principal
    return await service.get_document(knowledge_base_id, document_id)


@router.delete(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}",
    response_model=DeletionView,
)
async def delete_knowledge_document(
    knowledge_base_id: UUID,
    document_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> DeletionView:
    del principal
    return await service.delete_document(knowledge_base_id, document_id)


@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}/versions",
    response_model=list[KnowledgeDocumentVersionView],
)
async def list_knowledge_versions(
    knowledge_base_id: UUID,
    document_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> list[KnowledgeDocumentVersionView]:
    del principal
    return await service.list_versions(knowledge_base_id, document_id)


@router.post(
    "/knowledge-ingestions/{job_id}/confirm",
    response_model=KnowledgeIngestionView,
)
async def confirm_knowledge_ingestion(
    job_id: UUID,
    command: EmptyKnowledgeCommand,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> KnowledgeIngestionView:
    del command, principal
    return await service.confirm_ingestion(job_id)


@router.get(
    "/knowledge-ingestions/{job_id}",
    response_model=KnowledgeIngestionView,
)
async def get_knowledge_ingestion(
    job_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> KnowledgeIngestionView:
    del principal
    return await service.get_ingestion(job_id)


@router.post(
    "/knowledge-ingestions/{job_id}/retry",
    response_model=KnowledgeIngestionView,
)
async def retry_knowledge_ingestion(
    job_id: UUID,
    command: EmptyKnowledgeCommand,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> KnowledgeIngestionView:
    del command, principal
    return await service.retry_ingestion(job_id)


@router.post(
    "/knowledge-bases/{knowledge_base_id}/url-ingestions",
    response_model=KnowledgeIngestionView,
    status_code=status.HTTP_201_CREATED,
)
async def accept_url_ingestion(
    knowledge_base_id: UUID,
    request: UrlIngestionRequest,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> KnowledgeIngestionView:
    del principal
    return await service.accept_url(knowledge_base_id, request, idempotency_key)
