from __future__ import annotations

import os
from collections.abc import Mapping

import httpx
from langchain_core.tools import ToolException
from pydantic import ValidationError

from app.agent.params.subagents.knowledge_researcher.config import LIMITS
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeSearchResponse,
    SafeCorrelation,
    SnapshotId,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeRetrievalScope,
    SelectedScope,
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

    async def search(
        self,
        *,
        query: str,
        scope: KnowledgeRetrievalScope,
        expected_snapshot_id: SnapshotId | None,
        correlation: SafeCorrelation,
    ) -> KnowledgeSearchResponse:
        source = self._environment if self._environment is not None else os.environ
        try:
            config = load_api_server_environment(source)
        except WorkspaceRuntimeConfigurationError:
            raise KnowledgeSearchClientError("internal_failure") from None
        safe_query = query.strip()
        if (
            not safe_query
            or len(safe_query) > LIMITS.max_query_chars
            or len(safe_query.encode("utf-8")) > LIMITS.max_query_bytes
        ):
            raise KnowledgeSearchClientError("knowledge_scope_invalid")
        body = {
            "query": safe_query,
            "scope": scope.model_dump(by_alias=True, mode="json"),
            "expectedSnapshotId": expected_snapshot_id,
            "correlation": correlation.model_dump(by_alias=True, mode="json"),
        }
        try:
            async with httpx.AsyncClient(
                trust_env=False, timeout=LIMITS.api_timeout_seconds, transport=self._transport
            ) as client:
                response = await client.post(
                    f"{config.api_server_url}/api/internal/v1/knowledge/search",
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
            if response.status_code == 200:
                result = KnowledgeSearchResponse.model_validate(payload)
                if (
                    expected_snapshot_id is not None
                    and result.snapshot_id != expected_snapshot_id
                ) or (
                    isinstance(scope, SelectedScope)
                    and result.resolved_knowledge_base_ids != scope.knowledge_base_ids
                ):
                    raise KnowledgeSearchClientError("internal_failure")
                return result
            if isinstance(payload, dict) and isinstance(payload.get("error"), dict):
                error = payload["error"]
                if error.get("category") == "KNOWLEDGE_SEARCH_FAILED":
                    details = error.get("details")
                    if isinstance(details, dict) and details.get("code") in _API_CODES:
                        raise KnowledgeSearchClientError(details["code"])
        except (ValueError, ValidationError):
            pass
        raise KnowledgeSearchClientError("internal_failure")
