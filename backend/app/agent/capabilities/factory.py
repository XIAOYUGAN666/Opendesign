from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any

from langchain_core.tools import BaseTool

from app.agent.capabilities.catalog import CapabilityCatalog
from app.agent.capabilities.mcp import build_mcp_control_tools, load_mcp_tools
from app.agent.capabilities.web import build_web_search_tools
from app.modules.connectors.service import mcp_runtime_service
from app.modules.connectors.tools import build_mcp_runtime_status_tools
from app.modules.knowledge.agent.tools import build_knowledge_search_tool
from app.modules.knowledge.retrieval import service as retrieval_service
from app.platform.config import AppSettings


class KnowledgeRetrievalService:
    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings

    def search(
        self,
        query: str,
        *,
        top_k: int,
        vector_weight: float,
        similarity_threshold: float,
        source_ids: list[str] | None = None,
    ) -> dict[str, Any]:
        result = retrieval_service.run_retrieval_test(
            query,
            top_k=top_k,
            vector_weight=vector_weight,
            similarity_threshold=similarity_threshold,
            source_ids=source_ids,
            settings=self.settings,
        )
        return retrieval_service.retrieval_result_to_dict(result)


def build_capability_catalog_from_tools(
    *,
    mcp_tools: Sequence[BaseTool] = (),
    web_tools: Sequence[BaseTool] = (),
    knowledge_tools: Sequence[BaseTool] = (),
    builtin_tools: Sequence[BaseTool] = (),
    settings: AppSettings | None = None,
    mcp_runtime_service_instance: Any | None = None,
) -> CapabilityCatalog:
    catalog = CapabilityCatalog()
    if settings is not None:
        catalog.register_many(
            build_mcp_control_tools(settings),
            source="builtin",
            group="mcp",
            risk_level="read",
            read_only=True,
            enabled_by_default=True,
        )
        runtime_service = mcp_runtime_service_instance or mcp_runtime_service()
        catalog.register_many(
            build_mcp_runtime_status_tools(runtime_service),
            source="builtin",
            group="mcp",
            risk_level="read",
            read_only=True,
            enabled_by_default=True,
        )
    catalog.register_many(
        builtin_tools,
        source="builtin",
        group="builtin",
        risk_level="read",
        read_only=True,
        enabled_by_default=True,
    )
    catalog.register_many(mcp_tools, source="mcp")
    catalog.register_many(
        web_tools,
        source="web",
        group="web_search",
        requires_flag="web_search_enabled",
        risk_level="read",
        read_only=True,
    )
    catalog.register_many(
        knowledge_tools,
        source="rag",
        group="knowledge",
        requires_flag="dlubal_knowledge_enabled",
        risk_level="read",
        read_only=True,
    )
    return catalog


async def build_capability_catalog(settings: AppSettings) -> CapabilityCatalog:
    mcp_tools = await load_mcp_tools(settings)
    runtime_service = await asyncio.to_thread(mcp_runtime_service)
    web_tools = build_web_search_tools()
    knowledge_tool = build_knowledge_search_tool(KnowledgeRetrievalService(settings))
    return build_capability_catalog_from_tools(
        mcp_tools=mcp_tools,
        web_tools=web_tools,
        knowledge_tools=[knowledge_tool],
        settings=settings,
        mcp_runtime_service_instance=runtime_service,
    )
