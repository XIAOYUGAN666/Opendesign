from __future__ import annotations

import asyncio
import inspect
import logging
import sys
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager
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
from src.modules.knowledge.ingestion.pipeline import compose_knowledge_worker
from src.modules.knowledge.ingestion.sources.url import AioHttpPinnedTransport, UrlSourceRouter
from src.modules.knowledge.integrations.concurrency import (
    ConcurrencyLimitedMinerU,
    ConcurrencyLimitedMultimodalEmbeddings,
    ConcurrencyLimitedTextEmbeddings,
)
from src.modules.knowledge.integrations.mineru import MinerUClient
from src.modules.knowledge.integrations.openai_embeddings import FastEmbedBM25, OpenAITextEmbeddings
from src.modules.knowledge.integrations.openrouter_embeddings import OpenRouterMultimodalEmbeddings
from src.modules.knowledge.integrations.qdrant import QdrantIntegrationError, QdrantKnowledgeStore
from src.modules.knowledge.retrieval.coordinator import KnowledgeRetrievalCoordinator
from src.modules.knowledge.service import KnowledgeService
from src.modules.workspaces.filesystem.task_expiry import WorkspaceTaskExpiry

logger = logging.getLogger(__name__)


class KnowledgeWorkerPort(Protocol):
    async def start(self) -> None: ...

    async def recover_nonterminal(self) -> int: ...

    async def stop(self) -> None: ...


KnowledgeIntegrationFactory = Callable[[Settings, ArtifactStore], KnowledgeIntegrations]


def _default_knowledge_integrations(
    settings: Settings, store: ArtifactStore
) -> KnowledgeIntegrations:
    if (
        settings.mineru_token is None
        or settings.openai_api_key is None
        or settings.openrouter_api_key is None
    ):
        raise ValueError("knowledge ingestion credentials are incomplete")
    from qdrant_client import AsyncQdrantClient

    model_cache = store.root / "provider-cache" / "fastembed"
    model_cache.mkdir(parents=True, exist_ok=True)
    qdrant = AsyncQdrantClient(
        url=str(settings.qdrant_url).rstrip("/"),
        api_key=(
            settings.qdrant_api_key.get_secret_value()
            if settings.qdrant_api_key is not None
            else None
        ),
    )
    return KnowledgeIntegrations(
        mineru=ConcurrencyLimitedMinerU(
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
        ),
        text_embeddings=ConcurrencyLimitedTextEmbeddings(
            OpenAITextEmbeddings(settings.openai_api_key),
            settings.knowledge_openai_concurrency,
        ),
        sparse_embeddings=FastEmbedBM25(cache_dir=str(model_cache)),
        multimodal_embeddings=ConcurrencyLimitedMultimodalEmbeddings(
            OpenRouterMultimodalEmbeddings(settings.openrouter_api_key),
            settings.knowledge_openrouter_concurrency,
        ),
        vector_store=QdrantKnowledgeStore(
            qdrant,
            write_concurrency=settings.knowledge_qdrant_write_concurrency,
        ),
    )


async def _close_owned_knowledge_integrations(integrations: KnowledgeIntegrations) -> None:
    for owner in (integrations.mineru, getattr(integrations.vector_store, "client", None)):
        close = getattr(owner, "close", None)
        if close is None:
            continue
        result = close()
        if inspect.isawaitable(result):
            await result


async def _run_workspace_task_expiry(expiry: WorkspaceTaskExpiry) -> None:
    while True:
        await asyncio.sleep(900)
        try:
            await expiry.expire_batch(limit=64)
        except Exception:
            logger.exception("workspace task expiry sweep failed")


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
    active_integrations = knowledge_integrations
    active_worker = knowledge_worker
    owns_integrations = False

    @asynccontextmanager
    async def service_lifespan(app: FastAPI) -> AsyncIterator[None]:
        nonlocal active_integrations, active_worker, owns_integrations
        health_check = getattr(app.state, "database_health_check", None)
        if health_check is None:
            health_check = lambda: verify_database_health(active_settings)
        await health_check()
        store = ArtifactStore(
            app.state.knowledge_artifact_root,
            max_source_bytes=app.state.knowledge_max_source_bytes,
        )
        if active_integrations is None and active_settings.knowledge_ingestion_configured:
            factory = knowledge_integration_factory or _default_knowledge_integrations
            active_integrations = await asyncio.to_thread(factory, active_settings, store)
            owns_integrations = True
            app.state.knowledge_integrations = active_integrations
        if (
            active_integrations is not None
            and active_settings.openai_api_key is not None
            and active_settings.openrouter_api_key is not None
            and isinstance(active_integrations.vector_store, QdrantKnowledgeStore)
            and callable(getattr(active_integrations.text_embeddings, "embed_query", None))
            and callable(getattr(active_integrations.sparse_embeddings, "embed_query", None))
            and callable(
                getattr(active_integrations.multimodal_embeddings, "embed_text_query", None)
            )
        ):
            try:
                await active_integrations.vector_store.verify_search_schema()
            except QdrantIntegrationError:
                app.state.knowledge_retrieval = None
            else:
                app.state.knowledge_retrieval = KnowledgeRetrievalCoordinator(
                    session_factory=app.state.session_factory,
                    text_embeddings=active_integrations.text_embeddings,
                    sparse_embeddings=active_integrations.sparse_embeddings,
                    multimodal_embeddings=active_integrations.multimodal_embeddings,
                    vector_store=active_integrations.vector_store,
                    artifact_store=store,
                )
        if active_worker is None and active_integrations is not None and owns_integrations:
            active_worker = compose_knowledge_worker(
                app.state.session_factory,
                store,
                active_integrations,
                concurrency=active_settings.knowledge_worker_concurrency,
            )
            app.state.knowledge_worker = active_worker
        knowledge_service = KnowledgeService(
            app.state.session_factory,
            app.state.knowledge_artifact_root,
            active_integrations,
            max_source_bytes=app.state.knowledge_max_source_bytes,
            url_source_router_factory=app.state.knowledge_url_source_router_factory,
        )
        await knowledge_service.recover_stale_local_staging()
        if active_worker is not None:
            await active_worker.start()
            await active_worker.recover_nonterminal()
        extraction = ExtractionService(
            get_attachment_service(Request({"type": "http", "app": app})),
            concurrency=active_settings.attachment_extraction_concurrency,
            timeout_seconds=active_settings.attachment_extraction_timeout_seconds,
        )
        app.state.attachment_extraction = extraction
        await extraction.start()
        task_expiry_task = asyncio.create_task(
            _run_workspace_task_expiry(app.state.workspace_task_expiry),
            name="workspace-task-expiry",
        )
        try:
            yield
        finally:
            await extraction.stop()
            task_expiry_task.cancel()
            await asyncio.gather(task_expiry_task, return_exceptions=True)
            if active_worker is not None:
                await active_worker.stop()
            if owns_integrations and active_integrations is not None:
                await _close_owned_knowledge_integrations(active_integrations)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        try:
            async with service_lifespan(app):
                yield
        finally:
            await owned_database_engine.dispose()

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
    app.state.knowledge_integrations = active_integrations
    app.state.knowledge_retrieval = None
    app.state.knowledge_max_source_bytes = active_settings.knowledge_max_source_bytes
    app.state.knowledge_url_source_router_factory = knowledge_url_source_router_factory
    app.state.knowledge_worker = active_worker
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
        ingestion = (
            "ready"
            if active_settings.knowledge_ingestion_configured
            and isinstance(app.state.knowledge_integrations, KnowledgeIntegrations)
            else "configurationRequired"
        )
        return {
            "ok": True,
            "service": "api-server",
            "schemaVersion": 1,
            "capabilities": {
                "knowledgeCatalog": "ready",
                "knowledgeIngestion": ingestion,
                "knowledgeRetrieval": (
                    "ready"
                    if isinstance(app.state.knowledge_retrieval, KnowledgeRetrievalCoordinator)
                    else "configurationRequired"
                ),
            },
        }

    return app
