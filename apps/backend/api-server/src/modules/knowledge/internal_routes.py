from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends

from src.infrastructure.auth.principals import (
    Principal,
    require_agent_principal,
    require_tauri_principal,
)
from src.interfaces.api.dependencies import get_knowledge_research, get_knowledge_service
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.contracts import (
    EvidenceValidity,
    KnowledgeSearchRequest,
    KnowledgeSearchResponse,
    ResearchContextView,
    ResearchOpenRequest,
    ResearchValidateRequest,
)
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

AgentPrincipal = Annotated[Principal, Depends(require_agent_principal)]
ResearchOwner = Annotated[ResearchService, Depends(get_knowledge_research)]


@agent_knowledge_router.post(
    "/research-contexts", response_model=ResearchContextView, status_code=201
)
async def open_research_context(
    request: ResearchOpenRequest, principal: AgentPrincipal, service: ResearchOwner
) -> ResearchContextView:
    context = await service.open(request.scope, request.correlation, principal=principal)
    return ResearchContextView(id=context.id, expires_at=context.expires_at)


@agent_knowledge_router.post(
    "/research-contexts/{context_id}/validate", response_model=EvidenceValidity
)
async def validate_research_context(
    context_id: UUID,
    request: ResearchValidateRequest,
    principal: AgentPrincipal,
    service: ResearchOwner,
) -> EvidenceValidity:
    return await service.validate(
        context_id, request.evidence, request.correlation, principal=principal
    )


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
) -> KnowledgeSearchResponse:
    del principal, request
    raise KnowledgeSearchFailure("retrieval_unavailable")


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
