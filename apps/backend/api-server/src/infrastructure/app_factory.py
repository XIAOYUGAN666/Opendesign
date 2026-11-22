from __future__ import annotations

import asyncio
import inspect
import logging
import sys
from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Protocol
from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.infrastructure.config.settings import Settings, get_settings, resolve_api_server_data_dir
from src.infrastructure.database.health import verify_database_health
from src.infrastructure.database.session import create_session_factory
from src.infrastructure.logging.configuration import configure_logging
from src.infrastructure.middleware import install_middleware
from src.interfaces.api.dependencies import get_attachment_service
from src.interfaces.api.internal.v1 import router as internal_api_v1_router
from src.interfaces.api.v1 import router as api_v1_router
from src.modules.attachments.extraction import ExtractionService
from src.modules.common.exceptions import ApiContractViolation, ApiError
from src.modules.common.schemas import ApiErrorBody, ApiErrorEnvelope
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.composition import KnowledgeIntegrations
from src.modules.knowledge.deletion import KnowledgeDeletionCoordinator
from src.modules.knowledge.generation import GenerationCoordinator
from src.modules.knowledge.indexing.qdrant import KnowledgeQdrantIndex
from src.modules.knowledge.indexing.rebuild import IndexProfileCoordinator
from src.modules.knowledge.indexing.stage import IndexProjectionStage
from src.modules.knowledge.ingestion.compilation.library import LibraryPublisher
from src.modules.knowledge.ingestion.pipeline import (
    DefaultPipelineStageRunner,
    KnowledgePipeline,
    compose_knowledge_worker,
)
from src.modules.knowledge.ingestion.sources.url import AioHttpPinnedTransport, UrlSourceRouter
from src.modules.knowledge.ingestion.stages.compile import DocumentCompiler
from src.modules.knowledge.ingestion.stages.embed import EmbeddingRecoveryCache, EmbeddingStage
from src.modules.knowledge.ingestion.stages.enrich import Transformer
from src.modules.knowledge.ingestion.stages.indexing import KnowledgeIndexingStage
from src.modules.knowledge.ingestion.stages.parse import MinerUParseStage
from src.modules.knowledge.ingestion.worker import KnowledgeWorker
from src.modules.knowledge.integrations.bailian import BailianProvider
from src.modules.knowledge.integrations.concurrency import (
    ConcurrencyLimitedMinerU,
)
from src.modules.knowledge.integrations.mineru import MinerUClient
from src.modules.knowledge.integrations.qdrant import QdrantKnowledgeStore
from src.modules.knowledge.publication import PublicationService
from src.modules.knowledge.reading import KnowledgeReader
from src.modules.knowledge.representation.builder import RepresentationBuilder
from src.modules.knowledge.representation.canonical import CanonicalReader, CanonicalWriter
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.coordinator import KnowledgeRetrievalCoordinator
from src.modules.knowledge.retrieval.profile import production_representation_profile
from src.modules.knowledge.revisions import KnowledgeRevisionPublisher
from src.modules.knowledge.service import KnowledgeService, resume_source_under_claim
from src.modules.workspaces.filesystem.task_expiry import WorkspaceTaskExpiry

logger = logging.getLogger(__name__)


class KnowledgeWorkerPort(Protocol):
    async def enqueue(self, job_id: UUID) -> None: ...

    async def enqueue_deletion(self, job_id: UUID) -> None: ...
    async def start(self) -> None: ...

    async def recover_nonterminal(self) -> int: ...

    async def stop(self) -> None: ...


KnowledgeIntegrationFactory = Callable[[Settings, ArtifactStore], KnowledgeIntegrations]


async def _complete_cleanup(callback: Callable[[], object]) -> None:
    async def invoke() -> None:
        result = callback()
        if inspect.isawaitable(result):
            await result

    task = asyncio.create_task(invoke())
    cancelled = False
    while not task.done():
        try:
            await asyncio.shield(task)
        except asyncio.CancelledError:
            cancelled = True
        except Exception:  # noqa: BLE001 -- no private resource exception is logged.
            break
    try:
        task.result()
    except Exception:  # noqa: BLE001 -- the exit stack must close every remaining owner.
        logger.error("API resource cleanup failed")
        if cancelled:
            raise asyncio.CancelledError from None
        raise RuntimeError("api_server_cleanup_failed") from None
    if cancelled:
        raise asyncio.CancelledError


def _register_owned_integrations(
    stack: AsyncExitStack, integrations: KnowledgeIntegrations
) -> None:
    seen: set[int] = set()
    for owner in (
        integrations.mineru,
        integrations.embeddings,
        getattr(integrations.vector_store, "client", integrations.vector_store),
    ):
        close = getattr(owner, "close", None)
        if callable(close) and id(owner) not in seen:
            seen.add(id(owner))
            stack.push_async_callback(_complete_cleanup, close)


def _default_knowledge_integrations(
    settings: Settings,
    store: ArtifactStore,
    stack: AsyncExitStack,
) -> KnowledgeIntegrations:
    del store
    if settings.mineru_token is None or settings.dashscope_api_key is None:
        raise RuntimeError("knowledge_configuration_required")
    from qdrant_client import AsyncQdrantClient

    mineru = ConcurrencyLimitedMinerU(
        MinerUClient(
            settings.mineru_token,
            proxy_url=settings.knowledge_mineru_proxy_url,
            artifact_transport=(
                AioHttpPinnedTransport(total_timeout_seconds=120)
                if settings.knowledge_mineru_cdn_addresses
                else None
            ),
            artifact_addresses=settings.knowledge_mineru_cdn_addresses,
        ),
        settings.knowledge_mineru_concurrency,
    )
    stack.push_async_callback(_complete_cleanup, mineru.close)
    embeddings = BailianProvider(
        settings.dashscope_api_key, workspace_id=settings.knowledge_bailian_workspace_id
    )
    stack.push_async_callback(_complete_cleanup, embeddings.close)
    client = AsyncQdrantClient(
        url=str(settings.qdrant_url).rstrip("/"),
        api_key=settings.qdrant_api_key.get_secret_value() if settings.qdrant_api_key else None,
    )
    stack.push_async_callback(_complete_cleanup, client.close)
    return KnowledgeIntegrations(
        mineru=mineru,
        embeddings=embeddings,
        vector_store=QdrantKnowledgeStore(client),
        reranker=embeddings,
        enrichment=embeddings,
        dense=embeddings,
    )


async def _run_workspace_task_expiry(expiry: WorkspaceTaskExpiry) -> None:
    while True:
        await asyncio.sleep(900)
        try:
            await expiry.expire_batch(limit=64)
        except Exception:  # noqa: BLE001 -- expiry retry logs no private database exception.
            logger.error("workspace task expiry sweep failed")


def configure_windows_asyncio_policy() -> None:
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())


def uvicorn_selector_event_loop_factory() -> asyncio.AbstractEventLoop:
    """Return the loop factory required by psycopg's async driver on Windows."""
    return asyncio.SelectorEventLoop()


def _correlation_id(request: Request) -> UUID:
    value = getattr(request.state, "correlation_id", None)
    try:
        return UUID(str(value))
    except (TypeError, ValueError):
        return uuid4()


def _error_response(request: Request, error: ApiError) -> JSONResponse:
    envelope = ApiErrorEnvelope(
        error=ApiErrorBody(
            category=error.category,
            retryable=error.retryable,
            correlation_id=_correlation_id(request),
            details=error.details,
        )
    )
    return JSONResponse(
        status_code=error.status_code, content=envelope.model_dump(by_alias=True, mode="json")
    )


def create_app(
    settings: Settings | None = None,
    *,
    knowledge_integrations: KnowledgeIntegrations | None = None,
    knowledge_url_source_router_factory: Callable[[ArtifactStore], UrlSourceRouter] | None = None,
    knowledge_worker: KnowledgeWorkerPort | None = None,
    knowledge_integration_factory: KnowledgeIntegrationFactory | None = None,
) -> FastAPI:
    configure_windows_asyncio_policy()
    active_settings = settings or get_settings()
    development = active_settings.api_server_environment == "development"

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with AsyncExitStack() as stack:
            stack.push_async_callback(_complete_cleanup, owned_database_engine.dispose)
            app.state.knowledge_ready = False
            try:
                health_check = getattr(app.state, "database_health_check", None)
                await (health_check() if health_check else verify_database_health(active_settings))
                store = ArtifactStore(
                    app.state.knowledge_artifact_root,
                    max_source_bytes=active_settings.knowledge_max_source_bytes,
                )
                integrations = knowledge_integrations
                if integrations is None and active_settings.knowledge_ingestion_configured:
                    if knowledge_integration_factory is None:
                        integrations = _default_knowledge_integrations(
                            active_settings, store, stack
                        )
                    else:
                        integrations = knowledge_integration_factory(active_settings, store)
                        _register_owned_integrations(stack, integrations)
                if integrations is not None and isinstance(
                    integrations.vector_store, QdrantKnowledgeStore
                ):
                    await integrations.vector_store.verify_server_capability()
                worker = knowledge_worker
                deletion = None
                index_profiles = None
                library_compilation = None
                service: KnowledgeService
                if integrations is not None:
                    sessions = app.state.session_factory
                    profile = production_representation_profile()
                    reader, writer = (
                        CanonicalReader(sessions, store),
                        CanonicalWriter(sessions, store),
                    )
                    cache = EmbeddingRecoveryCache(store)
                    hybrid_index = None
                    if integrations.dense is not None and isinstance(
                        integrations.vector_store, QdrantKnowledgeStore
                    ):
                        hybrid_index = IndexProjectionStage(
                            sessions,
                            store,
                            reader,
                            KnowledgeQdrantIndex(integrations.vector_store.client),
                            integrations.dense,
                        )
                        index_profiles = IndexProfileCoordinator(sessions, hybrid_index)
                        library_compilation = LibraryPublisher(
                            sessions, store, hybrid_index.index, integrations.dense
                        )
                    coordinator = GenerationCoordinator(
                        sessions,
                        store,
                        reader,
                        RepresentationBuilder(
                            reader,
                            store,
                            Transformer(integrations.enrichment)
                            if integrations.enrichment
                            else None,
                            DocumentCompiler(integrations.enrichment, integrations.embeddings)
                            if integrations.enrichment
                            else None,
                        ),
                        EmbeddingStage(integrations.embeddings, store, cache),
                        KnowledgeIndexingStage(integrations.vector_store),
                        hybrid_index=hybrid_index,
                    )
                    publication = PublicationService(
                        sessions, store, verify_hybrid=hybrid_index is not None
                    )
                    deletion = KnowledgeDeletionCoordinator(
                        sessions,
                        store,
                        integrations.vector_store,
                        coordinator,
                        publication,
                        profile=profile,
                    )
                    if worker is None:

                        async def resume_source(identifier: UUID) -> None:
                            await resume_source_under_claim(sessions, store, identifier)

                        async def run_batch(identifier: UUID) -> None:
                            # Bound before start: one Service and worker, no setter or shadow owner.
                            await service.run_document_batch(identifier)

                        pipeline = KnowledgePipeline(
                            sessions,
                            DefaultPipelineStageRunner(
                                sessions,
                                store,
                                MinerUParseStage(sessions, store, integrations.mineru),
                                writer,
                                reader,
                                coordinator,
                                publication,
                                profile=profile,
                            ),
                            resume_source_under_claim=resume_source,
                            cache=cache,
                        )
                        revisions = KnowledgeRevisionPublisher(
                            sessions,
                            store,
                            writer,
                            reader,
                            coordinator,
                            publication,
                            profile=profile,
                            cache=cache,
                        )
                        worker = compose_knowledge_worker(
                            sessions,
                            pipeline,
                            concurrency=active_settings.knowledge_worker_concurrency,
                            revision_publisher=revisions,
                            deletion_runner=deletion.resume,
                            document_batch_runner=run_batch,
                            profile_runner=index_profiles.run if index_profiles else None,
                            cleanup_runner=hybrid_index.recover_cleanup if hybrid_index else None,
                            library_runner=library_compilation.run_pending
                            if library_compilation
                            else None,
                        )
                service = KnowledgeService(
                    app.state.session_factory,
                    store,
                    url_source_router_factory=knowledge_url_source_router_factory,
                    worker=worker,
                    deletion_coordinator=deletion,
                    index_profiles=index_profiles,
                    profile_enqueue=worker.enqueue_profile
                    if isinstance(worker, KnowledgeWorker)
                    else None,
                    library=library_compilation,
                )
                app.state.knowledge_service = service
                app.state.knowledge_research = ResearchService(
                    app.state.session_factory,
                    store,
                    restore_watermark_floor=active_settings.knowledge_restore_watermark_floor,
                )
                app.state.knowledge_reader = KnowledgeReader(
                    app.state.session_factory,
                    store,
                    active_settings.api_server_agent_token.get_secret_value().encode(),
                )
                if (
                    integrations is not None
                    and integrations.reranker is not None
                    and isinstance(integrations.vector_store, QdrantKnowledgeStore)
                ):
                    app.state.knowledge_retrieval = KnowledgeRetrievalCoordinator(
                        app.state.session_factory,
                        integrations.vector_store,
                        integrations.embeddings,
                        integrations.reranker,
                        app.state.knowledge_reader,
                    )
                app.state.knowledge_integrations = integrations
                app.state.knowledge_worker = worker
                await service.recover_stale_local_staging()
                if worker is not None:
                    stack.push_async_callback(_complete_cleanup, worker.stop)
                    await worker.start()
                    await worker.recover_nonterminal()
                extraction = ExtractionService(
                    get_attachment_service(Request({"type": "http", "app": app})),
                    concurrency=active_settings.attachment_extraction_concurrency,
                    timeout_seconds=active_settings.attachment_extraction_timeout_seconds,
                )
                app.state.attachment_extraction = extraction
                stack.push_async_callback(_complete_cleanup, extraction.stop)
                await extraction.start()
                expiry_task = asyncio.create_task(
                    _run_workspace_task_expiry(app.state.workspace_task_expiry),
                    name="workspace-task-expiry",
                )

                async def stop_expiry() -> None:
                    expiry_task.cancel()
                    await asyncio.gather(expiry_task, return_exceptions=True)

                stack.push_async_callback(_complete_cleanup, stop_expiry)
                app.state.knowledge_ready = integrations is not None and worker is not None
            except Exception:  # noqa: BLE001 -- startup exceptions may contain credentials/URLs.
                raise RuntimeError("api_server_startup_failed") from None
            try:
                yield
            finally:
                app.state.knowledge_ready = False
                app.state.knowledge_research = None
                app.state.knowledge_reader = None
                app.state.knowledge_retrieval = None

    app = FastAPI(
        docs_url="/docs" if development else None,
        redoc_url="/redoc" if development else None,
        openapi_url="/openapi.json" if development else None,
        lifespan=lifespan,
    )
    app.dependency_overrides[get_settings] = lambda: active_settings
    app.state.session_factory = create_session_factory(active_settings)
    owned_database_engine = app.state.session_factory.kw["bind"]
    app.state.attachment_settings = active_settings
    app.state.api_server_data_dir = resolve_api_server_data_dir(active_settings.api_server_data_dir)
    app.state.workspace_task_expiry = WorkspaceTaskExpiry(
        app.state.session_factory,
        app.state.api_server_data_dir,
    )
    app.state.knowledge_artifact_root = app.state.api_server_data_dir / "knowledge"
    app.state.knowledge_integrations = knowledge_integrations
    app.state.knowledge_service = None
    app.state.knowledge_research = None
    app.state.knowledge_reader = None
    app.state.knowledge_retrieval = None
    app.state.knowledge_ready = False
    app.state.knowledge_max_source_bytes = active_settings.knowledge_max_source_bytes
    app.state.knowledge_url_source_router_factory = knowledge_url_source_router_factory
    app.state.knowledge_worker = knowledge_worker
    app.state.workspace_intent_ttl_seconds = active_settings.api_server_workspace_intent_ttl_seconds
    configure_logging()
    install_middleware(app, active_settings)
    app.include_router(api_v1_router)
    app.include_router(internal_api_v1_router)

    @app.exception_handler(ApiError)
    async def handle_api_error(request: Request, exc: ApiError) -> JSONResponse:
        return _error_response(request, exc)

    @app.exception_handler(RequestValidationError)
    async def handle_request_validation_error(
        request: Request,
        exc: RequestValidationError,
    ) -> JSONResponse:
        del exc
        return _error_response(request, ApiContractViolation())

    @app.get("/ok", include_in_schema=False)
    async def ok() -> dict[str, object]:
        ingestion = "ready" if app.state.knowledge_ready else "configurationRequired"
        return {
            "ok": True,
            "service": "api-server",
            "schemaVersion": 1,
            "capabilities": {
                "knowledgeCatalog": "ready",
                "knowledgeIngestion": ingestion,
                "knowledgeRetrieval": "unavailable",
            },
        }

    return app
