from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, status
from fastapi.responses import StreamingResponse
from pydantic import TypeAdapter, ValidationError

from src.infrastructure.auth.principals import Principal, require_public_principal
from src.interfaces.api.dependencies import get_knowledge_service
from src.modules.knowledge.indexing.profile import KnowledgeIndexProfile
from src.modules.knowledge.indexing.rebuild import IndexProfileView
from src.modules.knowledge.ingestion.compilation import CompilationKind
from src.modules.knowledge.ingestion.compilation.contracts import CompilationPlan
from src.modules.knowledge.ingestion.compilation.library_products import LibraryKind
from src.modules.knowledge.ingestion.stages.enrich import EnrichmentPlan
from src.modules.knowledge.retrieval.contracts import SourceLocation
from src.modules.knowledge.retrieval.read_contracts import DocumentArtifactsPage
from src.modules.knowledge.schemas import (
    DeletionView,
    DocumentChunkingCommand,
    DocumentChunkingView,
    DocumentDeletionView,
    DocumentMetadataBatch,
    DocumentMetadataBatchItem,
    DocumentMetadataPatch,
    DocumentMetadataView,
    DocumentReprocessingCommand,
    EmptyKnowledgeCommand,
    KnowledgeBaseCreate,
    KnowledgeBaseDetailView,
    KnowledgeBaseOrderCommand,
    KnowledgeBaseOrderView,
    KnowledgeBasePatch,
    KnowledgeBaseView,
    KnowledgeChunkMutationCommand,
    KnowledgeChunkPage,
    KnowledgeChunkPageSize,
    KnowledgeChunkQuery,
    KnowledgeDocumentBatchCommand,
    KnowledgeDocumentDetailView,
    KnowledgeDocumentInfo,
    KnowledgeDocumentPatch,
    KnowledgeDocumentVersionView,
    KnowledgeDocumentView,
    KnowledgeDownloadView,
    KnowledgeIngestionPolicyView,
    KnowledgeIngestionView,
    KnowledgeOperationView,
    KnowledgePreviewView,
    KnowledgeSourcePage,
    LibraryArtifactDetail,
    LibraryArtifactDiff,
    LibraryArtifactPage,
    UrlIngestionRequest,
    WikiPublishCommand,
)
from src.modules.knowledge.service import KnowledgeService

router = APIRouter(tags=["knowledge"], dependencies=[Depends(require_public_principal)])
_location: TypeAdapter[SourceLocation] = TypeAdapter(SourceLocation)


@router.get("/knowledge-bases/{base_id}/artifacts")
async def browse_artifacts(
    base_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    kind: LibraryKind | None = None,
    key: Annotated[str | None, Query(pattern=r"^[0-9a-f]{64}$")] = None,
    slug: Annotated[str | None, Query(min_length=1, max_length=200)] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> LibraryArtifactPage:
    return await service.browse_artifacts(base_id, kind, key, offset, limit, slug=slug)


@router.get("/knowledge-bases/{base_id}/artifacts/diff")
async def compare_artifacts(
    base_id: UUID,
    before: UUID,
    after: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> LibraryArtifactDiff:
    return await service.compare_library_artifacts(base_id, before, after)


@router.get("/knowledge-bases/{base_id}/artifacts/{version_id}")
async def get_artifact_version(
    base_id: UUID,
    version_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> LibraryArtifactDetail:
    return await service.get_library_artifact(base_id, version_id)


@router.post("/knowledge-bases/{base_id}/artifacts/{version_id}/wiki-publications")
async def publish_wiki(
    base_id: UUID,
    version_id: UUID,
    command: WikiPublishCommand,
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> LibraryArtifactDetail:
    return await service.publish_wiki(base_id, version_id, command, idempotency_key)


@router.get("/knowledge-bases/{base_id}/index-profile")
async def get_index_profile(
    base_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    rebuild_id: UUID | None = None,
) -> IndexProfileView:
    return await service.get_index_profile(base_id, rebuild_id)


@router.put("/knowledge-bases/{base_id}/index-profile")
async def set_index_profile(
    base_id: UUID,
    profile: KnowledgeIndexProfile,
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> IndexProfileView:
    return await service.set_index_profile(base_id, profile, idempotency_key)


@router.get("/knowledge-bases/{base_id}/compilation", response_model=CompilationPlan)
async def get_compilation(
    base_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> CompilationPlan:
    return await service.get_compilation(base_id)


@router.put("/knowledge-bases/{base_id}/compilation", response_model=CompilationPlan)
async def set_compilation(
    base_id: UUID,
    plan: CompilationPlan,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> CompilationPlan:
    return await service.set_compilation(base_id, plan)


@router.post(
    "/knowledge-bases/{base_id}/documents/reprocess",
    response_model=list[KnowledgeIngestionView],
    status_code=status.HTTP_202_ACCEPTED,
)
async def reprocess_documents(
    base_id: UUID,
    command: DocumentReprocessingCommand,
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> tuple[KnowledgeIngestionView, ...]:
    return await service.reprocess_documents(base_id, command, idempotency_key)


@router.get("/knowledge-bases/{base_id}/enrichment", response_model=EnrichmentPlan)
async def get_enrichment(
    base_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> EnrichmentPlan:
    return await service.get_enrichment(base_id)


@router.put("/knowledge-bases/{base_id}/enrichment", response_model=EnrichmentPlan)
async def set_enrichment(
    base_id: UUID,
    plan: EnrichmentPlan,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> EnrichmentPlan:
    return await service.set_enrichment(base_id, plan)


@router.patch(
    "/knowledge-bases/{base_id}/documents/metadata", response_model=list[DocumentMetadataView]
)
async def patch_batch_metadata(
    base_id: UUID,
    command: DocumentMetadataBatch,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> tuple[DocumentMetadataView, ...]:
    return await service.patch_document_metadata(base_id, command)


@router.get("/knowledge-bases/{base_id}/documents/{document_id}/metadata")
async def get_document_metadata(
    base_id: UUID,
    document_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> DocumentMetadataView:
    return await service.get_document_metadata(base_id, document_id)


@router.patch("/knowledge-bases/{base_id}/documents/{document_id}/metadata")
async def patch_document_metadata(
    base_id: UUID,
    document_id: UUID,
    command: DocumentMetadataPatch,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> DocumentMetadataView:
    batch = DocumentMetadataBatch(
        documents=(
            DocumentMetadataBatchItem(
                document_id=document_id,
                values=command.values,
                expected_revision=command.expected_revision,
            ),
        )
    )
    return (await service.patch_document_metadata(base_id, batch))[0]


@router.get(
    "/knowledge-bases/{base_id}/documents/{document_id}/chunking",
    response_model=DocumentChunkingView,
)
async def get_document_chunking(
    base_id: UUID,
    document_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> DocumentChunkingView:
    return await service.get_document_chunking(base_id, document_id)


@router.put(
    "/knowledge-bases/{base_id}/documents/{document_id}/chunking",
    response_model=DocumentChunkingView,
)
async def set_document_chunking(
    base_id: UUID,
    document_id: UUID,
    command: DocumentChunkingCommand,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> DocumentChunkingView:
    return await service.set_document_chunking(base_id, document_id, command.template)


@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}/versions/{version_id}/download",
    response_model=KnowledgeDownloadView,
)
async def get_download(
    knowledge_base_id: UUID,
    document_id: UUID,
    version_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> KnowledgeDownloadView:
    return await service.get_download(knowledge_base_id, document_id, version_id)


@router.patch(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}",
    response_model=KnowledgeDocumentDetailView,
)
async def patch_document(
    knowledge_base_id: UUID,
    document_id: UUID,
    command: KnowledgeDocumentPatch,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> KnowledgeDocumentDetailView:
    return await service.patch_document(knowledge_base_id, document_id, command, idempotency_key)


@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}/info",
    response_model=KnowledgeDocumentInfo,
)
async def get_document_info(
    knowledge_base_id: UUID,
    document_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> KnowledgeDocumentInfo:
    return await service.get_document_info(knowledge_base_id, document_id)


@router.post(
    "/knowledge-bases/{knowledge_base_id}/document-batch-operations",
    response_model=KnowledgeOperationView,
    status_code=202,
)
async def document_batch(
    knowledge_base_id: UUID,
    command: KnowledgeDocumentBatchCommand,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> KnowledgeOperationView:
    return await service.submit_document_batch(knowledge_base_id, command, idempotency_key)


@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}/previews/{version_id}",
    response_model=KnowledgePreviewView,
)
async def get_preview(
    knowledge_base_id: UUID,
    document_id: UUID,
    version_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> KnowledgePreviewView:
    return await service.get_preview(knowledge_base_id, document_id, version_id)


@router.get("/knowledge-bases/{base_id}/documents/{document_id}/versions/{version_id}/source-view")
async def get_source_view(
    base_id: UUID,
    document_id: UUID,
    version_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    page: Annotated[int | None, Query(ge=1)] = None,
    focus: Annotated[str | None, Query(max_length=2000)] = None,
    page_size: Annotated[KnowledgeChunkPageSize, Query(alias="pageSize")] = 20,
) -> KnowledgeSourcePage:
    try:
        location = _location.validate_json(focus) if focus else None
    except ValidationError:
        raise HTTPException(status_code=422, detail="Invalid source location") from None
    return await service.source_view(base_id, document_id, version_id, page, location, page_size)


@router.get("/knowledge-bases/{base_id}/documents/{document_id}/versions/{version_id}/artifacts")
async def get_document_artifacts(
    base_id: UUID,
    document_id: UUID,
    version_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    kind: CompilationKind | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DocumentArtifactsPage:
    return await service.get_document_artifacts(
        base_id, document_id, version_id, kind, offset, limit
    )


@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}/versions/{version_id}/assets/{asset_id}",
    response_class=StreamingResponse,
)
async def get_asset(
    knowledge_base_id: UUID,
    document_id: UUID,
    version_id: UUID,
    asset_id: UUID,
    request: Request,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> StreamingResponse:
    from src.modules.knowledge.assets import stream_asset

    asset = await service.get_asset(knowledge_base_id, document_id, version_id, asset_id)
    return await stream_asset(
        service.store,
        asset,
        request.headers.get("range"),
        request.headers.get("if-range"),
    )


@router.get(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}/chunks",
    response_model=KnowledgeChunkPage,
)
async def list_chunks(
    knowledge_base_id: UUID,
    document_id: UUID,
    query: Annotated[KnowledgeChunkQuery, Query()],
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> KnowledgeChunkPage:
    return await service.list_chunks(knowledge_base_id, document_id, query)


@router.post(
    "/knowledge-bases/{knowledge_base_id}/documents/{document_id}/chunk-mutations",
    response_model=KnowledgeOperationView,
    status_code=202,
)
async def mutate_chunks(
    knowledge_base_id: UUID,
    document_id: UUID,
    command: KnowledgeChunkMutationCommand,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> KnowledgeOperationView:
    return await service.submit_chunk_mutation(
        knowledge_base_id, document_id, command, idempotency_key
    )


@router.get("/knowledge-operations/{operation_id}", response_model=KnowledgeOperationView)
async def get_operation(
    operation_id: UUID, service: Annotated[KnowledgeService, Depends(get_knowledge_service)]
) -> KnowledgeOperationView:
    return await service.get_operation(operation_id)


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


@router.get("/knowledge-bases/order", response_model=KnowledgeBaseOrderView)
async def get_base_order(
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
) -> KnowledgeBaseOrderView:
    return await service.get_base_order()


@router.put("/knowledge-bases/order", response_model=KnowledgeBaseOrderView)
async def reorder_bases(
    request: KnowledgeBaseOrderCommand,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> KnowledgeBaseOrderView:
    return await service.reorder_bases(request, idempotency_key)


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
    "/knowledge-bases/{knowledge_base_id}/document-deletions",
    response_model=list[DocumentDeletionView],
)
async def list_document_deletions(
    knowledge_base_id: UUID,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
) -> list[DocumentDeletionView]:
    del principal
    return await service.list_document_deletions(knowledge_base_id)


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


@router.post("/knowledge-ingestions/{job_id}/cancel", response_model=KnowledgeIngestionView)
async def cancel_ingestion(
    job_id: UUID,
    command: EmptyKnowledgeCommand,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> KnowledgeIngestionView:
    del command
    return await service.cancel_ingestion(job_id, idempotency_key)


@router.post(
    "/knowledge-ingestions/{job_id}/retry",
    response_model=KnowledgeIngestionView,
)
async def retry_knowledge_ingestion(
    job_id: UUID,
    command: EmptyKnowledgeCommand,
    service: Annotated[KnowledgeService, Depends(get_knowledge_service)],
    principal: Annotated[Principal, Depends(require_public_principal)],
    idempotency_key: Annotated[UUID, Header(alias="Idempotency-Key")],
) -> KnowledgeIngestionView:
    del command, principal
    return await service.retry_ingestion(job_id, idempotency_key)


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
