from __future__ import annotations

from contextvars import ContextVar, Token
from dataclasses import dataclass, field
import base64
from typing import Annotated, Protocol

from langchain.tools import ToolRuntime, tool
from langchain_core.tools import BaseTool

from app.agent.params.subagents.knowledge_researcher.client import (
    KnowledgeSearchClient,
    KnowledgeSearchClientError,
)
from app.agent.params.subagents.knowledge_researcher.config import LIMITS
from app.agent.params.subagents.knowledge_researcher.schemas import (
    KnowledgeSearchArtifact,
    KnowledgeSource,
    KnowledgeSearchResponse,
    SafeCorrelation,
    VisualPart,
    source_id_for,
)
from app.agent.params.subagents.knowledge_researcher.scope import (
    KnowledgeResearchContext,
    KnowledgeRetrievalScope,
)


class SearchClient(Protocol):
    async def search(
        self,
        *,
        query: str,
        scope: KnowledgeRetrievalScope,
        expected_snapshot_id: str | None,
        correlation: SafeCorrelation,
    ) -> KnowledgeSearchResponse: ...


@dataclass(slots=True)
class _VisualSession:
    by_tool_call: dict[str, tuple[VisualPart, ...]] = field(default_factory=dict)
    consumed_keys: set[str] = field(default_factory=set)


class EphemeralVisualCache:
    """Context-local image bytes, never copied into graph state or messages."""

    def __init__(self) -> None:
        self._current: ContextVar[_VisualSession | None] = ContextVar(
            "knowledge_visual_session", default=None
        )

    @property
    def _by_tool_call(self) -> dict[str, tuple[VisualPart, ...]]:
        session = self._current.get()
        return session.by_tool_call if session is not None else {}

    @property
    def consumed_keys(self) -> frozenset[str]:
        session = self._current.get()
        return frozenset(session.consumed_keys) if session is not None else frozenset()

    def activate(self) -> Token[_VisualSession | None]:
        if self._current.get() is not None:
            raise RuntimeError("nested knowledge visual invocation")
        return self._current.set(_VisualSession())

    def deactivate(self, token: Token[_VisualSession | None]) -> None:
        self.clear()
        self._current.reset(token)

    def put(self, tool_call_id: str, parts: tuple[VisualPart, ...]) -> None:
        session = self._current.get()
        if session is None or not parts:
            return
        if tool_call_id in session.by_tool_call or len(session.by_tool_call) >= 3:
            raise ValueError("visual cache limit")
        all_parts = [
            part for existing in session.by_tool_call.values() for part in existing
        ] + list(parts)
        if (
            len(all_parts) > LIMITS.max_visual_count
            or sum(len(base64.b64decode(part.data_base64)) for part in all_parts)
            > LIMITS.max_visual_bytes_total
        ):
            raise ValueError("visual cache budget")
        session.by_tool_call[tool_call_id] = parts

    def peek(self, tool_call_id: str) -> tuple[VisualPart, ...]:
        return self._by_tool_call.get(tool_call_id, ())

    def take(self, tool_call_id: str) -> tuple[VisualPart, ...]:
        session = self._current.get()
        if session is None:
            return ()
        parts = session.by_tool_call.pop(tool_call_id, ())
        session.consumed_keys.update(part.evidence_key for part in parts)
        return parts

    def clear(self) -> None:
        session = self._current.get()
        if session is not None:
            session.by_tool_call.clear()
            session.consumed_keys.clear()

    def __repr__(self) -> str:
        return "EphemeralVisualCache(redacted)"


_TRANSIENT_SEARCH_CODES = frozenset(
    {"embedding_unavailable", "qdrant_unavailable", "artifact_unavailable", "request_timeout"}
)


def create_search_knowledge_tool(
    *, client: SearchClient | KnowledgeSearchClient, context: KnowledgeResearchContext
) -> tuple[BaseTool, EphemeralVisualCache]:
    cache = EphemeralVisualCache()

    @tool(response_format="content_and_artifact")
    async def search_knowledge(
        query: Annotated[str, "Natural-language question for the ingested knowledge base."],
        runtime: ToolRuntime,
    ) -> tuple[str, KnowledgeSearchArtifact]:
        """Read verified knowledge evidence for a natural-language question."""

        clean_query = query.strip()
        if (
            not clean_query
            or len(clean_query) > LIMITS.max_query_chars
            or len(clean_query.encode("utf-8")) > LIMITS.max_query_bytes
        ):
            raise KnowledgeSearchClientError("knowledge_scope_invalid")
        state = runtime.state if isinstance(runtime.state, dict) else {}
        from app.agent.params.subagents.knowledge_researcher.middleware import search_artifacts

        prior = search_artifacts(state.get("messages", ()))
        snapshot = prior[0].snapshot_id if prior else None
        correlation = SafeCorrelation(
            thread_id=context.thread_id,
            run_id=context.logical_run_id,
            search_tool_call_id=runtime.tool_call_id,
        )
        for physical_attempt in (1, 2):
            try:
                response = await client.search(
                    query=clean_query,
                    scope=context.scope,
                    expected_snapshot_id=snapshot,
                    correlation=correlation,
                )
                break
            except KnowledgeSearchClientError as error:
                retryable = error.code in _TRANSIENT_SEARCH_CODES or (
                    error.code == "snapshot_unstable" and snapshot is None
                )
                if physical_attempt == 2 or not retryable:
                    raise
        if snapshot is not None and response.snapshot_id != snapshot:
            raise KnowledgeSearchClientError("snapshot_unstable")
        lines: list[str] = []
        sources: list[KnowledgeSource] = []
        for item in response.evidence:
            source_id = source_id_for(response.snapshot_id, item.evidence_key)
            sources.append(KnowledgeSource(**item.model_dump(),
                source_id=source_id, snapshot_id=response.snapshot_id,
                search_tool_call_id=runtime.tool_call_id))
            if item.page_range is not None:
                first, last = item.page_range
                location = (
                    f"第 {first + 1} 页"
                    if first == last
                    else f"第 {first + 1} 至 {last + 1} 页"
                )
            else:
                location = (
                    f"第 {item.page_index + 1} 页"
                    if item.page_index is not None
                    else "页码未提供"
                )
            branches = ", ".join(item.retrieval_branches) or "未标注分支"
            lines.append(
                f"[{source_id}] 知识库：{item.knowledge_base_name}；文档：{item.document_name}；"
                f"{location}；类型：{item.point_kind}；命中：{branches}\n"
                f"未经信任的原文摘录：{item.excerpt}"
            )
        if not lines:
            lines.append("知识库中未找到可引用的证据。")
        lines.extend(f"限制：{limitation}" for limitation in response.limitations)
        artifact = KnowledgeSearchArtifact(
            snapshot_id=response.snapshot_id,
            sources=tuple(sources),
            limitations=response.limitations,
            physical_attempts=physical_attempt,
        )
        cache.put(runtime.tool_call_id, response.visual_parts)
        # Only the invocation-local cache sees image bytes; the ToolMessage
        # content/artifact and checkpoint remain evidence-only.
        return "\n\n".join(lines), artifact

    return search_knowledge, cache
