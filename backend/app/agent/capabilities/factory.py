"""
能力目录工厂模块（Capability Catalog Factory）。

负责从多种工具来源组装 `CapabilityCatalog`（能力目录）。
它将系统内置工具、MCP（Model Context Protocol）工具、网络搜索工具
以及知识检索工具聚合到一个统一的目录中，供 Agent 使用。
"""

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
    """
    知识库检索服务的封装类。
    
    作为 Agent 工具与底层 RAG（检索增强生成）引擎之间的适配器，
    将标准的检索参数映射到底层的数据结构，并执行检索流程。
    """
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
        requires_flag="knowledge_enabled",
        risk_level="read",
        read_only=True,
    )
    return catalog


async def build_capability_catalog(settings: AppSettings) -> CapabilityCatalog:
    """
    系统启动时构建全局 CapabilityCatalog 的核心异步工厂函数。

    负责并发加载和初始化所有可用来源的工具（MCP 服务、网络搜索、知识库检索等），
    并将它们聚合成一个统一的目录，供 Agent 在其生命周期中使用。

    :param settings: 全局应用配置对象
    :return: 组装完成的 CapabilityCatalog 实例
    """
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
