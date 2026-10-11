from __future__ import annotations

from typing import Annotated, Protocol

from langchain.tools import ToolRuntime, tool
from langchain_core.tools import BaseTool

from app.agent.params.subagents.knowledge_researcher.visuals import EphemeralVisualCache
from app.agent.params.subagents.knowledge_researcher.middleware import search_artifacts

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
