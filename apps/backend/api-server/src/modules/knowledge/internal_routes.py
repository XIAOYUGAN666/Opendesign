from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from src.infrastructure.auth.principals import require_tauri_principal
from src.interfaces.api.dependencies import get_knowledge_service
from src.modules.knowledge.schemas import KnowledgeIngestionView, LocalFileIngestionRequest
from src.modules.knowledge.service import KnowledgeService

router = APIRouter(
    prefix="/knowledge-bases",
    include_in_schema=False,
    dependencies=[Depends(require_tauri_principal)],
)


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
