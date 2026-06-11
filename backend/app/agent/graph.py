from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator
from typing import Any

from langgraph_sdk.runtime import ServerRuntime

from app.agent.deep import build_opendesign_deep_agent
from app.agent.runtime.persistence import open_sqlite_checkpointer, open_sqlite_store
from app.agent.tools.registry import build_runtime_tool_registry
from app.runtime.config import SETTINGS


def _thread_id_from_runtime(runtime: ServerRuntime) -> str:
    execution_info = getattr(runtime, "execution_info", None)
    value = getattr(execution_info, "thread_id", None)
    text = str(value or "").strip()
    return text or "draft-thread"


@contextlib.asynccontextmanager
async def make_graph(runtime: ServerRuntime) -> AsyncIterator[Any]:
    async with open_sqlite_checkpointer(SETTINGS) as checkpointer:
        async with open_sqlite_store(SETTINGS) as store:
            registry = await build_runtime_tool_registry(SETTINGS)
            thread_id = _thread_id_from_runtime(runtime)
            graph = build_opendesign_deep_agent(
                settings=SETTINGS,
                checkpointer=checkpointer,
                store=store,
                thread_id=thread_id,
                base_tools=registry.tools,
            )
            yield graph
