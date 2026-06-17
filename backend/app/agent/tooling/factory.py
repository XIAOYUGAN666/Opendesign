from __future__ import annotations

from collections.abc import Sequence

from langchain_core.tools import BaseTool

from app.agent.tooling.catalog import AgentToolCatalog


def build_agent_tool_catalog_from_tools(
    *,
    mcp_tools: Sequence[BaseTool] = (),
    web_tools: Sequence[BaseTool] = (),
    knowledge_tools: Sequence[BaseTool] = (),
    builtin_tools: Sequence[BaseTool] = (),
) -> AgentToolCatalog:
    catalog = AgentToolCatalog()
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
