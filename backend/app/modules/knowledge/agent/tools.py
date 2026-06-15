from __future__ import annotations

import json
from dataclasses import asdict
from typing import Any

from langchain_core.tools import StructuredTool

from app.modules.knowledge.models import RetrievalResult

ANSWER_POLICY = "只使用检索返回的知识库证据回答；必须保留 citation；证据不足时说明缺少信息。"


def _result_to_dict(result: Any) -> dict[str, Any]:
    if isinstance(result, dict):
        return result
    if isinstance(result, RetrievalResult):
        return {"query": result.query, "hits": [asdict(hit) for hit in result.hits]}
    if hasattr(result, "to_dict"):
        return result.to_dict()
    return {"query": "", "hits": []}


def build_knowledge_search_tool(service):
    def search_knowledge(query: str, k: int = 8) -> str:
        """搜索 OpenDesign 主知识库并返回带引用的证据片段。"""

        result = _result_to_dict(
            service.search(
                query,
                top_k=k,
                vector_weight=0.3,
                similarity_threshold=0.2,
            )
        )
        hits = list(result.get("hits") or [])
        status = "ready" if hits else "no_hits"
        return json.dumps(
            {
                "status": status,
                "query": query,
                "hits": hits,
                "answer_policy": ANSWER_POLICY,
                "error": None if hits else "知识库没有命中足够相关的内容",
            },
            ensure_ascii=False,
        )

    tool = StructuredTool.from_function(
        func=search_knowledge,
        name="search_knowledge",
        description="搜索 OpenDesign 主知识库，返回带 citation 的证据片段。",
    )
    tool.metadata = {"opendesign_tool_group": "knowledge", "risk_level": "read"}
    return tool
