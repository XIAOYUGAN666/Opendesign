from __future__ import annotations

import hashlib
import os
from collections.abc import Mapping
from uuid import UUID

import httpx
from langchain_core.tools import ToolException
from pydantic import BaseModel, ValidationError

from app.agent.params.subagents.knowledge_researcher.config import LIMITS
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    BrowseRequest,
    BrowseResult,
    ChunkReadRequest,
    ChunkReadResult,
    DocumentArtifactsPage,
    DocumentArtifactsRequest,
    EvidenceValidity,
    LibraryArtifactDetail,
    PublicationSnapshotView,
    PublishedDocumentsPage,
    PublishedDocumentsRequest,
    ReadRequest,
    ReadResult,
    ResearchContextView,
    ResearchOpenRequest,
    ResearchValidateRequest,
    SafeSearchCorrelation,
    SearchRequest,
    SearchResult,
    VisualReadRequest,
)
from app.workspace_runtime.environment import (
    WorkspaceRuntimeConfigurationError,
    load_api_server_environment,
)


class KnowledgeSearchClientError(ToolException):
    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


_API_CODES = frozenset(
    {
        "knowledge_scope_invalid",
        "knowledge_scope_empty",
        "snapshot_unstable",
        "research_context_expired",
        "research_context_stale",
        "research_context_unavailable",
        "retrieval_unavailable",
        "embedding_unavailable",
        "qdrant_unavailable",
        "qdrant_schema_mismatch",
        "artifact_unavailable",
        "invalid_visual_asset",
        "request_timeout",
        "internal_failure",
    }
)


class KnowledgeSearchClient:
    def __init__(
        self,
        *,
        environment: Mapping[str, str] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._environment = environment
        self._transport = transport

    async def open(self, request: ResearchOpenRequest) -> ResearchContextView:
        return await self._post(
            "research-contexts", request, ResearchContextView, status=201
        )

    async def open_publication_snapshot(
        self, request: ResearchOpenRequest
    ) -> PublicationSnapshotView:
        return await self._post(
            "publication-snapshots", request, PublicationSnapshotView, status=201
        )

    async def read(self, context_id: UUID, request: ReadRequest) -> ReadResult:
        return await self._post(
            f"research-contexts/{context_id}/read", request, ReadResult
        )

    async def published_documents(
        self, context_id: UUID, request: PublishedDocumentsRequest
    ) -> PublishedDocumentsPage:
        return await self._post(
            f"research-contexts/{context_id}/documents", request, PublishedDocumentsPage
        )

    async def read_chunks(self, context_id: UUID, request: ChunkReadRequest) -> ChunkReadResult:
        return await self._post(
            f"research-contexts/{context_id}/chunks/read", request, ChunkReadResult
        )

    async def document_artifacts(
        self, context_id: UUID, request: DocumentArtifactsRequest
    ) -> DocumentArtifactsPage:
        return await self._post(
            f"research-contexts/{context_id}/document-artifacts", request, DocumentArtifactsPage
        )

    async def library_artifact(
        self, context_id: UUID, version_id: UUID, correlation: SafeSearchCorrelation,
    ) -> LibraryArtifactDetail:
        return await self._post(
            f"research-contexts/{context_id}/library-artifacts/{version_id}",
            correlation,
            LibraryArtifactDetail,
        )

    async def browse(self, context_id: UUID, request: BrowseRequest) -> BrowseResult:
        return await self._post(
            f"research-contexts/{context_id}/browse", request, BrowseResult
        )

    async def validate(
        self, context_id: UUID, request: ResearchValidateRequest
    ) -> EvidenceValidity:
        return await self._post(
            f"research-contexts/{context_id}/validate", request, EvidenceValidity
        )

    async def search_context(
        self, context_id: UUID, request: SearchRequest
    ) -> SearchResult:
        return await self._post(
            f"research-contexts/{context_id}/search", request, SearchResult
        )

    async def visual(self, context_id: UUID, request: VisualReadRequest) -> bytes:
        source = self._environment if self._environment is not None else os.environ
        try:
            config = load_api_server_environment(source)
            receipt = request.visual.model_dump(mode="json")
            size = int(receipt["size_bytes"])
            if not 1 <= size <= LIMITS.max_visual_bytes_each:
                raise KnowledgeSearchClientError("invalid_visual_asset")
            async with (
                httpx.AsyncClient(
                    trust_env=False,
                    timeout=LIMITS.api_timeout_seconds,
                    transport=self._transport,
                ) as client,
                client.stream(
                    "POST",
                    f"{config.api_server_url}/api/internal/v1/knowledge/research-contexts/{context_id}/visual",
                    json=request.model_dump(by_alias=True, mode="json"),
                    headers={
                        "Authorization": f"Bearer {config.api_server_agent_token.get_secret_value()}"
                    },
                ) as response,
            ):
                if (
                    response.status_code != 200
                    or response.headers.get("content-type") != "image/png"
                ):
                    raise KnowledgeSearchClientError("invalid_visual_asset")
                data = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=64 * 1024):
                    if len(data) + len(chunk) > size:
                        raise KnowledgeSearchClientError("invalid_visual_asset")
                    data.extend(chunk)
            if (
                len(data) != size
                or hashlib.sha256(data).hexdigest() != receipt["sha256"]
                or not data.startswith(b"\x89PNG\r\n\x1a\n")
            ):
                raise KnowledgeSearchClientError("invalid_visual_asset")
            return bytes(data)
        except httpx.TimeoutException:
            raise KnowledgeSearchClientError("request_timeout") from None
        except (WorkspaceRuntimeConfigurationError, httpx.HTTPError, OSError):
            raise KnowledgeSearchClientError("internal_failure") from None

    async def _post[T: BaseModel](
        self, operation: str, request: BaseModel, model: type[T], *, status: int = 200
    ) -> T:
        source = self._environment if self._environment is not None else os.environ
        try:
            config = load_api_server_environment(source)
        except WorkspaceRuntimeConfigurationError:
            raise KnowledgeSearchClientError("internal_failure") from None
        body = request.model_dump(by_alias=True, mode="json")
        try:
            async with httpx.AsyncClient(
                trust_env=False,
                timeout=LIMITS.api_timeout_seconds,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    f"{config.api_server_url}/api/internal/v1/knowledge/{operation}",
                    json=body,
                    headers={
                        "Authorization": f"Bearer {config.api_server_agent_token.get_secret_value()}"
                    },
                )
        except httpx.TimeoutException:
            raise KnowledgeSearchClientError("request_timeout") from None
        except (httpx.HTTPError, OSError):
            raise KnowledgeSearchClientError("internal_failure") from None
        try:
            payload = response.json()
            if response.status_code == status:
                return model.model_validate(payload)
            if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
                error = payload["error"]
                if error.get("category") == "KNOWLEDGE_SEARCH_FAILED":
                    details = error.get("details")
                    if isinstance(details, dict) and details.get("code") in _API_CODES:
                        raise KnowledgeSearchClientError(details["code"])
        except (ValueError, ValidationError):
            pass
        raise KnowledgeSearchClientError("internal_failure")
