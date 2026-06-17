from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator
from typing import Any

from langgraph_sdk.runtime import ServerRuntime

from app.agent.coordinator import build_opendesign_coordinator
from app.agent.tooling.factory import build_agent_tool_catalog_from_tools
from app.integrations.web_search import build_web_search_tools
from app.modules.connectors.service import mcp_runtime_service
from app.modules.connectors.tools import build_mcp_runtime_status_tools
from app.modules.knowledge.agent.tools import build_knowledge_agent_tools
from app.platform.config import SETTINGS
from app.platform.database.langgraph import open_sqlite_checkpointer, open_sqlite_store


def _thread_id_from_runtime(runtime: ServerRuntime) -> str:
    execution_info = getattr(runtime, "execution_info", None)
    value = getattr(execution_info, "thread_id", None)
    text = str(value or "").strip()
    return text or "draft-thread"


@contextlib.asynccontextmanager
async def make_graph(runtime: ServerRuntime) -> AsyncIterator[Any]:
    async with open_sqlite_checkpointer(SETTINGS) as checkpointer:
        async with open_sqlite_store(SETTINGS) as store:
            runtime_service = await asyncio.to_thread(mcp_runtime_service)
            catalog = build_agent_tool_catalog_from_tools(
                builtin_tools=build_mcp_runtime_status_tools(runtime_service),
                web_tools=build_web_search_tools(),
                knowledge_tools=build_knowledge_agent_tools(SETTINGS),
            )
            thread_id = _thread_id_from_runtime(runtime)
            graph = build_opendesign_coordinator(
                settings=SETTINGS,
                checkpointer=checkpointer,
                store=store,
                thread_id=thread_id,
                base_tools=catalog.tools,
            )
            yield graph
