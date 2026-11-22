from __future__ import annotations

import asyncio
import json
from typing import Literal

from langchain_core.tools import StructuredTool
from pydantic import Field
from qdrant_client import models as q

from app.agent.params.subagents.knowledge_researcher.retrieval.artifacts import (
    ArtifactRetrieval,
    ArtifactSearch,
    DocumentOutline,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.engine import (
    QDRANT_ERRORS,
    hit,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.evidence import (
    EvidenceRead,
)
from app.agent.params.subagents.knowledge_researcher.retrieval.filters import libraries
from app.agent.params.subagents.knowledge_researcher.retrieval.models import (
    Query,
    RetrievalFailure,
    RetrievalModel,
    RetrievalResult,
    SearchTarget,
)


class VisualSearch(RetrievalModel):
    query: Query
    target: SearchTarget = Field(default_factory=SearchTarget)
    media_types: tuple[Literal["image", "table", "chart", "formula"], ...] = Field(
        default=("image", "table", "chart", "formula"),
        min_length=1,
        max_length=4,
    )


async def search_visual(
    artifacts: ArtifactRetrieval, request: VisualSearch
) -> RetrievalResult:
    snapshot = await artifacts.evidence.snapshot()
    engine = artifacts.engine
    engine.require_current(snapshot)
    selected = libraries(snapshot, request.target)
    kinds = set(request.media_types)
    if "image" in kinds:
        kinds.update(("picture", "figure"))
    if "formula" in kinds:
        kinds.add("equation")
    condition = q.FieldCondition(key="block_type", match=q.MatchAny(any=sorted(kinds)))

    async def lookup(library):
        try:
            points = await engine.ranked(
                library,
                request.target,
                request.query,
                "lexical",
                extra=(condition,),
            )
            return [
                row
                for rank, point in enumerate(points, 1)
                if (row := hit(point, library, rank, request.target)) is not None
            ], None
        except QDRANT_ERRORS:
            return [], RetrievalFailure(
                knowledge_base_id=library.id, code="qdrant_unavailable"
            )

    groups = await asyncio.gather(*(lookup(library) for library in selected))
    failures = tuple(issue for _, issue in groups if issue is not None)
    return RetrievalResult(
        query=request.query,
        hits=tuple(row for items, _ in groups for row in items)[:12],
        failures=failures,
        status=("unavailable" if len(failures) == len(selected) else "partial")
        if failures
        else "complete",
    )


def artifact_tools(owner: ArtifactRetrieval) -> tuple[StructuredTool, ...]:
    output = []

    def tool(name, description, schema, action):
        async def invoke(**kwargs):
            return await action(schema.model_validate(kwargs))

        output.append(
            StructuredTool.from_function(
                name=name,
                description=description,
                coroutine=invoke,
                args_schema=schema,
                handle_tool_error=True,
            )
        )

    for name, description, kind in (
        ("navigate_tree", "按主题浏览知识库导航树以及每个分支中的文档。", "navigation"),
        ("navigate_structure", "按问题查找文档 PageIndex 中相关章节。", "page_index"),
        ("navigate_mindmap", "按主题定位思维导图节点和分支。", "mindmap"),
        ("search_timeline", "按事件和日期查询，保留原文日期表达和精度。", "timeline"),
        ("wiki_query", "全文搜索已发布的 Wiki 页，或按 slug 打开关联页。", "wiki"),
    ):

        async def navigate(request, kind=kind):
            return await owner.search(kind, request)

        tool(name, description, ArtifactSearch, navigate)

    for name, description, kind in (
        (
            "list_document_outline",
            "按原文顺序分页展开指定文档的 PageIndex。",
            "page_index",
        ),
        (
            "graph_doc_outline",
            "分页查看指定文档中的实体、关系及每条关系的原文位置。",
            "graph",
        ),
    ):

        async def outline(request, kind=kind):
            return await owner.outline(request, kind)

        tool(name, description, DocumentOutline, outline)

    tool(
        "graph_explore",
        "匹配实体并沿图谱关系展开两跳，逐条返回关系出处。",
        ArtifactSearch,
        owner.graph,
    )
    tool(
        "search_compiled_claims",
        "先查切块，再查编译陈述。原文引句逐项校验后才成为证据。",
        ArtifactSearch,
        owner.claims,
    )
    tool(
        "read_evidence",
        "核对引句或回读切块及邻块。按工具返回的证据标识引用。",
        EvidenceRead,
        owner.evidence.read,
    )

    async def visual_candidates(request):
        return (await search_visual(owner, request)).model_dump(mode="json")

    async def read_visual(request):
        result = await owner.evidence.read(request, visuals=True)
        sources = [
            item["primary"] for item in result.get("items", ()) if "primary" in item
        ]
        return json.dumps(result, ensure_ascii=False), {
            "locators": [locator for item in sources for locator in item["locators"]],
            "visuals": [ref for item in sources for ref in item["visuals"]],
        }

    tool(
        "search_visual",
        "用图注、表中文字和 OCR 等搜索原始图表所在切块。",
        VisualSearch,
        visual_candidates,
    )

    async def read_visual_tool(**kwargs):
        return await read_visual(EvidenceRead.model_validate(kwargs))

    output.append(
        StructuredTool.from_function(
            name="read_visual",
            description="按原件和处理结果版本回读图表、原图定位、表头和注释。",
            coroutine=read_visual_tool,
            args_schema=EvidenceRead,
            response_format="content_and_artifact",
            handle_tool_error=True,
        )
    )
    return tuple(output)
