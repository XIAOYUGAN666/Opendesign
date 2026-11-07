from __future__ import annotations

from datetime import timedelta
from pathlib import Path

from fastapi import Request
from sqlalchemy.ext.asyncio import async_sessionmaker

from src.infrastructure.config.settings import Settings
from src.modules.attachments.composition import compose_attachments
from src.modules.attachments.extraction import ExtractionService
from src.modules.attachments.schemas import AttachmentScope
from src.modules.attachments.service import AttachmentService
from src.modules.common.exceptions import ApiContractViolation
from src.modules.knowledge.exceptions import KnowledgeSearchFailure
from src.modules.knowledge.reading import KnowledgeReader
from src.modules.knowledge.research import ResearchService
from src.modules.knowledge.retrieval.coordinator import KnowledgeRetrievalCoordinator
from src.modules.knowledge.service import KnowledgeService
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
    service = getattr(request.app.state, "knowledge_service", None)
    if not isinstance(service, KnowledgeService):
        raise ApiContractViolation()
    return service


def get_knowledge_research(request: Request) -> ResearchService:
    service = getattr(request.app.state, "knowledge_research", None)
    if not isinstance(service, ResearchService):
        raise KnowledgeSearchFailure("retrieval_unavailable")
    return service


def get_knowledge_reader(request: Request) -> KnowledgeReader:
    reader = getattr(request.app.state, "knowledge_reader", None)
    if not isinstance(reader, KnowledgeReader):
        raise KnowledgeSearchFailure("retrieval_unavailable")
    return reader


def get_knowledge_retrieval(request: Request) -> KnowledgeRetrievalCoordinator | None:
    service = getattr(request.app.state, "knowledge_retrieval", None)
    return service if isinstance(service, KnowledgeRetrievalCoordinator) else None
