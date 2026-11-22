from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Response

from src.infrastructure.auth.principals import (
    Principal,
    require_agent_principal,
    require_tauri_principal,
)
from src.interfaces.api.dependencies import (
    get_attachment_service,
    get_knowledge_reader,
    get_knowledge_research,
    get_knowledge_retrieval,
    get_knowledge_service,
)
from src.modules.attachments.service import AttachmentService
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.reading import KnowledgeReader, read_query_image
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.contracts import (
    EvidenceValidity,
    PublicationSnapshotView,
    PublishedDocumentsPage,
    PublishedDocumentsRequest,
    ResearchContextView,
    ResearchOpenRequest,
    ResearchValidateRequest,
    SafeSearchCorrelation,
)
from src.modules.knowledge.retrieval.coordinator import KnowledgeRetrievalCoordinator
from src.modules.knowledge.retrieval.read_contracts import (
    BrowseRequest,
    BrowseResult,
    ChunkReadRequest,
    ChunkReadResult,
    DocumentArtifactsPage,
    DocumentArtifactsRequest,
    ReadRequest,
    ReadResult,
    SearchRequest,
    SearchResult,
    VisualReadRequest,
)
from src.modules.knowledge.schemas import (
    KnowledgeImageIntakeRequest,
    KnowledgeImageIntakeView,
    KnowledgeIngestionView,
    LibraryArtifactDetail,
    LocalFileIngestionRequest,
    VersionedLocalFileIngestionRequest,
)
from src.modules.knowledge.service import KnowledgeService

router = APIRouter(
    prefix="/knowledge-bases",
    include_in_schema=False,
    dependencies=[Depends(require_tauri_principal)],
)

agent_knowledge_router = APIRouter(prefix="/knowledge")

AgentPrincipal = Annotated[Principal, Depends(require_agent_principal)]
ResearchOwner = Annotated[ResearchService, Depends(get_knowledge_research)]
EvidenceReader = Annotated[KnowledgeReader, Depends(get_knowledge_reader)]
AttachmentOwner = Annotated[AttachmentService, Depends(get_attachment_service)]


@agent_knowledge_router.post(
    "/publication-snapshots", response_model=PublicationSnapshotView, status_code=201
)
async def open_publication_snapshot(
    request: ResearchOpenRequest, principal: AgentPrincipal, service: ResearchOwner
) -> PublicationSnapshotView:
    return await service.open_publication_snapshot(
        request.scope, request.correlation, principal=principal
    )


@agent_knowledge_router.post("/research-contexts/{context_id}/documents")
async def browse_published_documents(
    context_id: UUID,
    request: PublishedDocumentsRequest,
    principal: AgentPrincipal,
    research: ResearchOwner,
) -> PublishedDocumentsPage:
    return await research.browse_documents(context_id, request, principal=principal)


@agent_knowledge_router.post("/research-contexts/{context_id}/library-artifacts/{version_id}")
async def read_library_artifact(
    context_id: UUID,
    version_id: UUID,
    correlation: SafeSearchCorrelation,
    principal: AgentPrincipal,
    research: ResearchOwner,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> LibraryArtifactDetail:
    context = await research.load(context_id, correlation, principal=principal)
    member = next((item for item in context.artifacts if item.version_id == version_id), None)
    if member is None:
        raise KnowledgeSearchFailure("artifact_unavailable")
    result = await service.get_library_artifact(member.knowledge_base_id, version_id)
    await research.load(context_id, correlation, principal=principal)
    return result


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


@agent_knowledge_router.post("/research-contexts/{context_id}/read", response_model=ReadResult)
async def read_research_evidence(
    context_id: UUID,
    request: ReadRequest,
    principal: AgentPrincipal,
    service: ResearchOwner,
    reader: EvidenceReader,
) -> ReadResult:
    context = await service.load(context_id, request.correlation, principal=principal)
    result = await reader.read(request, context)
    await service.load(context_id, request.correlation, principal=principal)
    return result


@agent_knowledge_router.post("/research-contexts/{context_id}/chunks/read")
async def read_original_chunks(
    context_id: UUID,
    request: ChunkReadRequest,
    principal: AgentPrincipal,
    service: ResearchOwner,
    reader: EvidenceReader,
) -> ChunkReadResult:
    context = await service.load(context_id, request.correlation, principal=principal)
    result = await reader.read_chunks(request, context)
    await service.load(context_id, request.correlation, principal=principal)
    return result


@agent_knowledge_router.post("/research-contexts/{context_id}/document-artifacts")
async def read_document_artifacts(
    context_id: UUID,
    request: DocumentArtifactsRequest,
    principal: AgentPrincipal,
    service: ResearchOwner,
    reader: EvidenceReader,
) -> DocumentArtifactsPage:
    context = await service.load(context_id, request.correlation, principal=principal)
    result = await reader.document_artifacts(request, context)
    await service.load(context_id, request.correlation, principal=principal)
    return result


@agent_knowledge_router.post("/research-contexts/{context_id}/browse", response_model=BrowseResult)
async def browse_research_evidence(
    context_id: UUID,
    request: BrowseRequest,
    principal: AgentPrincipal,
    service: ResearchOwner,
    reader: EvidenceReader,
) -> BrowseResult:
    context = await service.load(context_id, request.correlation, principal=principal)
    result = await reader.browse(request, context)
    await service.load(context_id, request.correlation, principal=principal)
    return result


@agent_knowledge_router.post(
    "/research-contexts/{context_id}/visual",
    response_class=Response,
    responses={200: {"content": {"image/png": {"schema": {"type": "string", "format": "binary"}}}}},
)
async def read_research_visual(
    context_id: UUID,
    request: VisualReadRequest,
    principal: AgentPrincipal,
    service: ResearchOwner,
    reader: EvidenceReader,
) -> Response:
    context = await service.load(context_id, request.correlation, principal=principal)
    data = await reader.read_visual(request.visual, context)
    await service.load(context_id, request.correlation, principal=principal)
    return Response(data, media_type="image/png", headers={"Cache-Control": "no-store"})


@agent_knowledge_router.post("/research-contexts/{context_id}/search", response_model=SearchResult)
async def search_research_evidence(
    context_id: UUID,
    request: SearchRequest,
    principal: AgentPrincipal,
    service: ResearchOwner,
    attachments: AttachmentOwner,
    retrieval: Annotated[KnowledgeRetrievalCoordinator | None, Depends(get_knowledge_retrieval)],
) -> SearchResult:
    context = await service.load(context_id, request.correlation, principal=principal)
    image = await read_query_image(attachments, request.image, context) if request.image else None
    if retrieval is None:
        raise KnowledgeSearchFailure("retrieval_unavailable")

    async def guard() -> None:
        await service.load(context_id, request.correlation, principal=principal)

    result = await retrieval.search(request, context, image=image, guard=guard)
    await guard()
    return result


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


@router.post(
    "/{knowledge_base_id}/document-intakes", response_model=tuple[KnowledgeIngestionView, ...]
)
async def accept_versioned_local_files(
    knowledge_base_id: UUID,
    request: VersionedLocalFileIngestionRequest,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> tuple[KnowledgeIngestionView, ...]:
    return await service.accept_local_files(knowledge_base_id, request)
