from __future__ import annotations

import contextlib
from collections.abc import AsyncIterator, Sequence
from typing import Any

from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph_sdk.runtime import ServerRuntime

from app.agent.nodes import build_call_model_node
from app.agent.rag.dlubal import (
    build_dlubal_answer_node,
    find_dlubal_tool,
    generate_dlubal_no_answer,
    generate_dlubal_query,
    grade_dlubal_results,
    request_dlubal_retrieval,
    rewrite_dlubal_query,
    route_after_dlubal_grade,
    route_dlubal_entry,
)
from app.agent.routing import route_after_model
from app.agent.runtime.persistence import open_sqlite_checkpointer, open_sqlite_store
from app.agent.state import AgentState
from app.agent.tools.hooks import ToolHookRegistry
from app.agent.tools.policy import PermissionPolicy
from app.agent.tools.registry import ToolRegistry, build_runtime_tool_registry
from app.agent.tools.tasks import configure_task_tool_hooks
from app.knowledge.store import KnowledgeAdminStore
from app.runtime.config import SETTINGS, AppSettings


def build_runtime_tool_hook_registry(
    tool_registry: ToolRegistry,
    settings: AppSettings,
) -> ToolHookRegistry:
    hooks = ToolHookRegistry(tool_registry.descriptors_by_name())
    hooks.register_pre_tool_use(
        PermissionPolicy(
            audit_store_factory=lambda: KnowledgeAdminStore(settings.admin_db_path),
        ).pre_tool_use
    )
    configure_task_tool_hooks(tool_registry, hooks)
    return hooks


def _build_tool_node(
    tools: Sequence[BaseTool],
    *,
    tool_hooks: ToolHookRegistry | None = None,
) -> ToolNode:
    if tool_hooks is None:
        return ToolNode(tools)
    return ToolNode(tools, awrap_tool_call=tool_hooks.awrap_tool_call)


def _build_graph(
    tools: Sequence[BaseTool] | None = None,
    checkpointer: Any | None = None,
    store: Any | None = None,
    settings: AppSettings | None = None,
    tool_hooks: ToolHookRegistry | None = None,
):
    settings = settings or SETTINGS
    all_tools = list(tools or [])
    dlubal_tool = find_dlubal_tool(all_tools)
    normal_tools = [tool for tool in all_tools if tool is not dlubal_tool]
    call_model = build_call_model_node(normal_tools, settings)

    builder = StateGraph(AgentState)
    builder.add_node("agent", call_model)

    if normal_tools:
        builder.add_node("tools", _build_tool_node(normal_tools, tool_hooks=tool_hooks))
        builder.add_conditional_edges("agent", route_after_model, {"tools": "tools", END: END})
        builder.add_edge("tools", "agent")
    else:
        builder.add_edge("agent", END)

    if dlubal_tool is None:
        builder.add_edge(START, "agent")
    else:

        def route_entry(state: dict[str, Any]) -> str:
            return route_dlubal_entry(state)

        builder.add_node("dlubal_generate_query", generate_dlubal_query)
        builder.add_node("dlubal_request_tool", request_dlubal_retrieval)
        builder.add_node(
            "dlubal_tools",
            _build_tool_node([dlubal_tool], tool_hooks=tool_hooks),
        )
        builder.add_node("dlubal_grade_results", grade_dlubal_results)
        builder.add_node("dlubal_rewrite_query", rewrite_dlubal_query)
        builder.add_node("dlubal_answer", build_dlubal_answer_node(settings))
        builder.add_node("dlubal_no_answer", generate_dlubal_no_answer)

        builder.add_conditional_edges(
            START,
            route_entry,
            {
                "dlubal_generate_query": "dlubal_generate_query",
                "agent": "agent",
            },
        )
        builder.add_edge("dlubal_generate_query", "dlubal_request_tool")
        builder.add_edge("dlubal_request_tool", "dlubal_tools")
        builder.add_edge("dlubal_tools", "dlubal_grade_results")
        builder.add_conditional_edges(
            "dlubal_grade_results",
            route_after_dlubal_grade,
            {
                "dlubal_answer": "dlubal_answer",
                "dlubal_rewrite_query": "dlubal_rewrite_query",
                "dlubal_no_answer": "dlubal_no_answer",
            },
        )
        builder.add_edge("dlubal_rewrite_query", "dlubal_request_tool")
        builder.add_edge("dlubal_answer", END)
        builder.add_edge("dlubal_no_answer", END)

    return builder.compile(checkpointer=checkpointer, store=store)


@contextlib.asynccontextmanager
async def make_graph(runtime: ServerRuntime) -> AsyncIterator[Any]:
    async with open_sqlite_checkpointer(SETTINGS) as checkpointer:
        async with open_sqlite_store(SETTINGS) as store:
            if runtime.execution_runtime:
                registry = await build_runtime_tool_registry(SETTINGS)
                tool_hooks = build_runtime_tool_hook_registry(registry, SETTINGS)
                yield _build_graph(
                    registry.tools,
                    checkpointer,
                    store,
                    SETTINGS,
                    tool_hooks,
                )
                return

            yield _build_graph([], checkpointer, store, SETTINGS)
