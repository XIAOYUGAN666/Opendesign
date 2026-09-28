from __future__ import annotations

from collections.abc import Callable
from datetime import timedelta
from pathlib import Path
from typing import cast

from fastapi import Request
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.infrastructure.config.settings import Settings
from src.modules.attachments.composition import compose_attachments
from src.modules.attachments.extraction import ExtractionService
from src.modules.attachments.schemas import AttachmentScope
from src.modules.attachments.service import AttachmentService
from src.modules.common.exceptions import ApiContractViolation
from src.modules.knowledge.artifacts.store import ArtifactStore
from src.modules.knowledge.composition import KnowledgeIntegrations
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.ingestion.sources.url import UrlSourceRouter
from src.modules.knowledge.retrieval.coordinator import KnowledgeRetrievalCoordinator
from src.modules.knowledge.service import KnowledgeEnqueuer, KnowledgeService
from src.modules.workspaces.service import WorkspaceService


def get_workspace_service(request: Request) -> WorkspaceService:
    session_factory = getattr(request.app.state, "session_factory", None)
    data_dir = getattr(request.app.state, "api_server_data_dir", None)
    workspace_intent_ttl_seconds = getattr(request.app.state, "workspace_intent_ttl_seconds", None)
    if (
        not isinstance(session_factory, async_sessionmaker)
        or not isinstance(data_dir, Path)
        or not isinstance(workspace_intent_ttl_seconds, int)
    ):
        raise ApiContractViolation()
    return WorkspaceService(
        session_factory,
        data_dir,
        workspace_intent_ttl=timedelta(seconds=workspace_intent_ttl_seconds),
    )


def get_attachment_service(request: Request) -> AttachmentService:
    workspaces = get_workspace_service(request)
    settings: Settings = request.app.state.attachment_settings

    async def validate_scope(scope: AttachmentScope) -> None:
        await workspaces.get_runtime_binding(scope.workspace_id, scope.workspace_binding_version)

    return compose_attachments(
        request.app.state.session_factory,
        request.app.state.api_server_data_dir,
        settings,
        validate_scope,
    )


def get_attachment_extraction(request: Request) -> ExtractionService:
    service = request.app.state.attachment_extraction
    if not isinstance(service, ExtractionService):
        raise ApiContractViolation()
    return service


def get_knowledge_service(request: Request) -> KnowledgeService:
    session_factory = getattr(request.app.state, "session_factory", None)
    artifact_root = getattr(request.app.state, "knowledge_artifact_root", None)
    integrations = getattr(request.app.state, "knowledge_integrations", None)
    max_source_bytes = getattr(request.app.state, "knowledge_max_source_bytes", None)
    url_source_router_factory = getattr(
        request.app.state, "knowledge_url_source_router_factory", None
    )
    worker = getattr(request.app.state, "knowledge_worker", None)
    if (
        not isinstance(session_factory, async_sessionmaker)
        or not isinstance(artifact_root, Path)
        or (integrations is not None and not isinstance(integrations, KnowledgeIntegrations))
        or not isinstance(max_source_bytes, int)
        or (url_source_router_factory is not None and not callable(url_source_router_factory))
    ):
        raise ApiContractViolation()
    return KnowledgeService(
        session_factory,
        artifact_root,
        integrations,
        max_source_bytes=max_source_bytes,
        url_source_router_factory=cast(
            Callable[[ArtifactStore], UrlSourceRouter] | None,
            url_source_router_factory,
        ),
        worker=cast(KnowledgeEnqueuer | None, worker),
    )


def get_knowledge_retrieval(request: Request) -> KnowledgeRetrievalCoordinator:
    coordinator = getattr(request.app.state, "knowledge_retrieval", None)
    if not isinstance(coordinator, KnowledgeRetrievalCoordinator):
        raise KnowledgeSearchFailure("embedding_unavailable")
    return coordinator
