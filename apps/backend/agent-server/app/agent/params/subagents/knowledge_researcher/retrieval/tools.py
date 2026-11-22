from __future__ import annotations

from collections.abc import Awaitable, Callable
from uuid import UUID

from langchain_core.tools import StructuredTool
from pydantic import Field

from app.agent.params.subagents.knowledge_researcher.client import KnowledgeSearchClient
from app.agent.params.subagents.knowledge_researcher.contracts_generated import (
    PublicationSnapshotView,
    PublishedDocumentsRequest,
    SafeSearchCorrelation,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import (
    DirectRetrieval,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.grep import grep_chunks
from app.agent.params.subagents.knowledge_researcher.retrieval.metadata import (
    MetadataSearch,
    search_metadata,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    ExactLocation,
    GrepInput,
    RetrievalModel,
    RetrievalResult,
    SearchInput,
)


class DocumentBrowse(RetrievalModel):
    knowledge_base_id: UUID | None = None
    offset: int = Field(default=0, ge=0)
    limit: int = Field(default=30, ge=1, le=100)


def _search_preview(result: RetrievalResult) -> dict:
    payload = result.model_dump(mode="json", exclude_none=True)
    for candidate in payload["hits"]:
        locations = {}
        for location in candidate["source_locations"]:
            # Region geometry is available on the verified original read.
            location.pop("region", None)
            locations.setdefault(tuple(location.items()), location)
        candidate["source_locations"] = list(locations.values())
    return payload


def direct_tools(
    engine: DirectRetrieval,
    snapshot: Callable[[], Awaitable[PublicationSnapshotView]],
    authority: KnowledgeSearchClient,
    correlation: SafeSearchCorrelation,
) -> tuple[StructuredTool, ...]:
    tools = []
    for mode, description in (
        (
            "hybrid",
            "用全文 BM25 和语义向量联合查找企业资料的原始切块，返回候选和出处。",
        ),
        ("lexical", "用全文 BM25 查找准确词语、标准编号或资料中的原话。"),
        ("semantic", "根据语义查找措辞不同的相关原始切块。"),
    ):

        async def recall(mode=mode, **kwargs):
            results = await engine.search(
                await snapshot(), SearchInput.model_validate(kwargs), mode
            )
            return [_search_preview(item) for item in results]

        tools.append(
            StructuredTool.from_function(
                name=f"search_{mode}",
                description=description,
                coroutine=recall,
                args_schema=SearchInput,
                handle_tool_error=True,
            )
        )

    async def locate(**kwargs):
        result = await engine.locate(
            await snapshot(), ExactLocation.model_validate(kwargs)
        )
        return result.model_dump(mode="json")

    async def metadata(**kwargs):
        result = await search_metadata(
            engine, await snapshot(), MetadataSearch.model_validate(kwargs)
        )
        return result.model_dump(mode="json")

    async def grep(**kwargs):
        result = await grep_chunks(
            engine, await snapshot(), GrepInput.model_validate(kwargs)
        )
        return result.model_dump(mode="json")

    async def browse(**kwargs):
        request = DocumentBrowse.model_validate(kwargs)
        current = await snapshot()
        result = await authority.published_documents(
            current.id,
            PublishedDocumentsRequest(correlation=correlation, **request.model_dump()),
        )
        return result.model_dump(mode="json", by_alias=True)

    for name, description, action, schema in (
        (
            "locate_evidence",
            "用切块、条款号、原页、工作表和行列范围定位资料。",
            locate,
            ExactLocation,
        ),
        (
            "search_metadata",
            "按文档元数据筛选文档，每组条件同时成立，任意一组成立即可。",
            metadata,
            MetadataSearch,
        ),
        (
            "grep_chunks",
            "用 RE2 检查原始切块正文。可扫描完整范围，也可仅复核 BM25 候选。",
            grep,
            GrepInput,
        ),
        (
            "browse_documents",
            "分页查看当前发布范围内的企业资料目录。",
            browse,
            DocumentBrowse,
        ),
    ):
        tools.append(
            StructuredTool.from_function(
                name=name,
                description=description,
                coroutine=action,
                args_schema=schema,
                handle_tool_error=True,
            )
        )
    return tuple(tools)
