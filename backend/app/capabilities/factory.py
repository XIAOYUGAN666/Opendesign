from __future__ import annotations

import asyncio
from collections.abc import Sequence
from typing import Any

from langchain_core.tools import BaseTool

from app.attachments.store import AttachmentStore
from app.attachments.tools import build_attachment_tools
from app.capabilities.catalog import CapabilityCatalog
from app.capabilities.mcp import build_mcp_control_tools, load_mcp_tools
from app.capabilities.web import build_web_search_tools
from app.knowledge.tools import build_dlubal_knowledge_tool
from app.mcp_runtime.service import mcp_runtime_service
from app.mcp_runtime.tools import build_mcp_runtime_status_tools
from app.runtime.config import AppSettings


def build_capability_catalog_from_tools(
    *,
    mcp_tools: Sequence[BaseTool] = (),
    web_tools: Sequence[BaseTool] = (),
    dlubal_tools: Sequence[BaseTool] = (),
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
        dlubal_tools,
        source="rag",
        group="dlubal_knowledge",
        requires_flag="dlubal_knowledge_enabled",
        risk_level="read",
        read_only=True,
    )
    return catalog


async def build_capability_catalog(settings: AppSettings) -> CapabilityCatalog:
    mcp_tools = await load_mcp_tools(settings)
    runtime_service = await asyncio.to_thread(mcp_runtime_service)
    web_tools = build_web_search_tools()
    dlubal_tool = build_dlubal_knowledge_tool(settings)
    attachment_tools = build_attachment_tools(
        store=AttachmentStore(settings.attachment_db_path),
        storage_root=settings.attachment_storage_root,
    )
    return build_capability_catalog_from_tools(
        mcp_tools=mcp_tools,
        web_tools=web_tools,
        dlubal_tools=[dlubal_tool],
        builtin_tools=attachment_tools,
        settings=settings,
        mcp_runtime_service_instance=runtime_service,
    )
