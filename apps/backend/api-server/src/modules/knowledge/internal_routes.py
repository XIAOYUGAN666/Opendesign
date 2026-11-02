from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from src.infrastructure.auth.principals import (
    Principal,
    require_agent_principal,
    require_tauri_principal,
)
from src.interfaces.api.dependencies import get_knowledge_retrieval, get_knowledge_service
from src.modules.knowledge.retrieval.contracts import (
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
)
from src.modules.knowledge.retrieval.coordinator import KnowledgeRetrievalCoordinator
from src.modules.knowledge.schemas import (
    KnowledgeImageIntakeRequest,
    KnowledgeImageIntakeView,
    KnowledgeIngestionView,
    LocalFileIngestionRequest,
)
from src.modules.knowledge.service import KnowledgeService

router = APIRouter(
    prefix="/knowledge-bases",
    include_in_schema=False,
    dependencies=[Depends(require_tauri_principal)],
)

agent_knowledge_router = APIRouter(prefix="/knowledge", include_in_schema=False)


@router.post(
    "/{base_id}/documents/{document_id}/image-intakes", response_model=KnowledgeImageIntakeView
)
async def accept_chunk_image(
    base_id: UUID,
    document_id: UUID,
    request: KnowledgeImageIntakeRequest,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> KnowledgeImageIntakeView:
    return await service.accept_chunk_image(base_id, document_id, request)


@agent_knowledge_router.post("/search", response_model=KnowledgeSearchResponse)
async def search_knowledge(
    request: KnowledgeSearchRequest,
    principal: Annotated[Principal, Depends(require_agent_principal)],
    service: Annotated[KnowledgeRetrievalCoordinator, Depends(get_knowledge_retrieval)],
) -> KnowledgeSearchResponse:
    del principal
    return await service.search(request)


@router.post(
    "/{knowledge_base_id}/ingestions",
    response_model=tuple[KnowledgeIngestionView, ...],
)
async def accept_local_files(
    knowledge_base_id: UUID,
    request: LocalFileIngestionRequest,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> tuple[KnowledgeIngestionView, ...]:
    return await service.accept_local_files(knowledge_base_id, request)
