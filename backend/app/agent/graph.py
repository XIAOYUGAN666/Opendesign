from __future__ import annotations

import asyncio
import contextlib
from collections.abc import AsyncIterator, Sequence
from typing import Any

from langchain_core.tools import BaseTool
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph_sdk.runtime import ServerRuntime

from app.agent.nodes import (
    build_background_notifications_node,
    build_call_model_node,
    build_task_snapshot_node,
    build_team_notifications_node,
)
from app.agent.rag.knowledge import (
    build_default_knowledge_source_registry,
    build_knowledge_answer_node,
    generate_knowledge_no_answer,
    grade_knowledge_results,
    request_knowledge_retrieval,
    rewrite_knowledge_query,
    route_after_knowledge_grade,
    route_after_knowledge_selection,
    select_knowledge_sources,
)
from app.agent.routing import route_after_model
from app.agent.runtime.background_tasks import BackgroundTaskManager, BackgroundTaskStore
from app.agent.runtime.execution_context import ExecutionCwdHook
from app.agent.runtime.persistence import open_sqlite_checkpointer, open_sqlite_store
from app.agent.runtime.task_system import AgentTaskStore
from app.agent.runtime.team import AgentTeamManager, AgentTeamStore
from app.agent.runtime.teammate_runner import (
    TaskExecutorTeammateExecutor,
    TeammateTaskRunner,
)
from app.agent.state import AgentState
from app.agent.tools.hooks import ToolHookRegistry
from app.agent.tools.mcp import McpToolProvider
from app.agent.tools.policy import PermissionPolicy
from app.agent.tools.registry import ToolRegistry, build_runtime_tool_registry
from app.agent.tools.tasks import TaskExecutor, configure_task_tool_hooks
from app.knowledge.store import KnowledgeAdminStore
from app.mcp_runtime.audit import McpAuditStore
from app.runtime.config import SETTINGS, AppSettings


def build_runtime_tool_hook_registry(
    tool_registry: ToolRegistry,
    settings: AppSettings,
    background_task_manager: BackgroundTaskManager | None = None,
    mcp_audit_store: McpAuditStore | None = None,
) -> ToolHookRegistry:
    if mcp_audit_store is None:
        mcp_audit_store = McpAuditStore(
            settings.admin_db_path.with_name("opendesign-mcp-audit.sqlite")
        )
    hooks = ToolHookRegistry(
        tool_registry.descriptors_by_name(),
        background_task_manager=background_task_manager,
        mcp_audit_store=mcp_audit_store,
    )
    hooks.register_pre_tool_use(
        PermissionPolicy(
            audit_store_factory=lambda: KnowledgeAdminStore(settings.admin_db_path),
        ).pre_tool_use
    )
    hooks.register_pre_tool_use(ExecutionCwdHook().pre_tool_use)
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


def _dedupe_tools_by_name(tools: Sequence[BaseTool]) -> list[BaseTool]:
    by_name: dict[str, BaseTool] = {}
    for tool in tools:
        name = str(getattr(tool, "name", "") or "")
        if name and name not in by_name:
            by_name[name] = tool
    return list(by_name.values())


def _build_dynamic_tool_node(
    tools: Sequence[BaseTool],
    mcp_tool_provider: McpToolProvider,
    *,
    tool_hooks: ToolHookRegistry | None = None,
):
    base_tools = list(tools)

    async def dynamic_tools(state: AgentState, runtime: Any) -> Any:
        candidate_tools = list(base_tools)
        try:
            candidate_tools.extend(await mcp_tool_provider.tools_for_state(dict(state)))
        except Exception:
            candidate_tools = list(base_tools)
        tool_node = _build_tool_node(
            _dedupe_tools_by_name(candidate_tools),
            tool_hooks=tool_hooks,
        )
        return await tool_node.ainvoke(state, getattr(runtime, "config", None))

    return dynamic_tools


def _build_graph(
    tools: Sequence[BaseTool] | None = None,
    checkpointer: Any | None = None,
    store: Any | None = None,
    settings: AppSettings | None = None,
    tool_hooks: ToolHookRegistry | None = None,
    background_task_manager: BackgroundTaskManager | None = None,
    task_store: AgentTaskStore | None = None,
    team_manager: AgentTeamManager | None = None,
    mcp_tool_provider: McpToolProvider | None = None,
):
    settings = settings or SETTINGS
    mcp_tool_provider = mcp_tool_provider or McpToolProvider(settings)
    all_tools = list(tools or [])
    knowledge_registry = build_default_knowledge_source_registry(tools=all_tools)
    knowledge_tool_ids = knowledge_registry.tool_ids
    normal_tools = [tool for tool in all_tools if id(tool) not in knowledge_tool_ids]
    call_model = build_call_model_node(
        normal_tools,
        settings,
        mcp_tool_provider=mcp_tool_provider,
    )

    builder = StateGraph(AgentState)
    builder.add_node("agent", call_model)
    if background_task_manager is not None:
        collect_background_notifications = build_background_notifications_node(
            background_task_manager
        )
        builder.add_node(
            "background_notifications_entry",
            collect_background_notifications,
        )
        builder.add_node(
            "background_notifications_after_tools",
            collect_background_notifications,
        )
    if task_store is not None:
        collect_task_snapshot = build_task_snapshot_node(task_store)
        builder.add_node("task_snapshot_entry", collect_task_snapshot)
        builder.add_node("task_snapshot_after_tools", collect_task_snapshot)
    if team_manager is not None:
        collect_team_notifications = build_team_notifications_node(team_manager)
        builder.add_node(
            "team_notifications_entry",
            collect_team_notifications,
        )
        builder.add_node(
            "team_notifications_after_tools",
            collect_team_notifications,
        )

    entry_nodes: list[str] = []
    if background_task_manager is not None:
        entry_nodes.append("background_notifications_entry")
    if team_manager is not None:
        entry_nodes.append("team_notifications_entry")
    if task_store is not None:
        entry_nodes.append("task_snapshot_entry")

    def wire_entry(target: str) -> None:
        current = START
        for node_name in entry_nodes:
            builder.add_edge(current, node_name)
            current = node_name
        builder.add_edge(current, target)

    def wire_after_tools() -> None:
        current = "tools"
        if background_task_manager is not None:
            builder.add_edge(current, "background_notifications_after_tools")
            current = "background_notifications_after_tools"
        if team_manager is not None:
            builder.add_edge(current, "team_notifications_after_tools")
            current = "team_notifications_after_tools"
        if task_store is not None:
            builder.add_edge(current, "task_snapshot_after_tools")
            current = "task_snapshot_after_tools"
        builder.add_edge(current, "agent")

    if normal_tools or mcp_tool_provider is not None:
        builder.add_node(
            "tools",
            _build_dynamic_tool_node(
                normal_tools,
                mcp_tool_provider,
                tool_hooks=tool_hooks,
            ),
        )
        builder.add_conditional_edges("agent", route_after_model, {"tools": "tools", END: END})
        wire_after_tools()
    else:
        builder.add_edge("agent", END)

    if not knowledge_registry.sources:
        wire_entry("agent")
    else:

        def select_sources(state: dict[str, Any]) -> dict[str, Any]:
            return select_knowledge_sources(state, knowledge_registry)

        def request_retrieval(state: dict[str, Any]) -> dict[str, Any]:
            return request_knowledge_retrieval(state, knowledge_registry)

        def grade_results(state: dict[str, Any]) -> dict[str, Any]:
            return grade_knowledge_results(state, knowledge_registry)

        def rewrite_query(state: dict[str, Any]) -> dict[str, Any]:
            return rewrite_knowledge_query(state, knowledge_registry)

        builder.add_node("knowledge_select_sources", select_sources)
        builder.add_node("knowledge_request_tool", request_retrieval)
        builder.add_node(
            "knowledge_tools",
            _build_tool_node(knowledge_registry.tools, tool_hooks=tool_hooks),
        )
        builder.add_node("knowledge_grade_results", grade_results)
        builder.add_node("knowledge_rewrite_query", rewrite_query)
        builder.add_node(
            "knowledge_answer",
            build_knowledge_answer_node(settings, knowledge_registry),
        )
        builder.add_node("knowledge_no_answer", generate_knowledge_no_answer)

        wire_entry("knowledge_select_sources")
        builder.add_conditional_edges(
            "knowledge_select_sources",
            route_after_knowledge_selection,
            {
                "knowledge_request_tool": "knowledge_request_tool",
                "agent": "agent",
            },
        )
        builder.add_edge("knowledge_request_tool", "knowledge_tools")
        builder.add_edge("knowledge_tools", "knowledge_grade_results")
        builder.add_conditional_edges(
            "knowledge_grade_results",
            route_after_knowledge_grade,
            {
                "knowledge_answer": "knowledge_answer",
                "knowledge_rewrite_query": "knowledge_rewrite_query",
                "knowledge_no_answer": "knowledge_no_answer",
            },
        )
        builder.add_edge("knowledge_rewrite_query", "knowledge_request_tool")
        builder.add_edge("knowledge_answer", END)
        builder.add_edge("knowledge_no_answer", END)

    return builder.compile(checkpointer=checkpointer, store=store)


@contextlib.asynccontextmanager
async def make_graph(runtime: ServerRuntime) -> AsyncIterator[Any]:
    async with open_sqlite_checkpointer(SETTINGS) as checkpointer:
        async with open_sqlite_store(SETTINGS) as store:
            background_task_manager = BackgroundTaskManager(
                BackgroundTaskStore(SETTINGS.background_task_db_path)
            )
            task_store = AgentTaskStore(SETTINGS.task_system_db_path)
            team_store = AgentTeamStore(SETTINGS.team_db_path)
            team_manager = AgentTeamManager(
                team_store,
                task_store=task_store,
                enable_idle_loops=True,
            )
            try:
                if runtime.execution_runtime:
                    registry = await build_runtime_tool_registry(
                        SETTINGS,
                        team_manager=team_manager,
                    )
                    mcp_audit_store = await asyncio.to_thread(
                        McpAuditStore,
                        SETTINGS.admin_db_path.with_name("opendesign-mcp-audit.sqlite"),
                    )
                    tool_hooks = build_runtime_tool_hook_registry(
                        registry,
                        SETTINGS,
                        background_task_manager,
                        mcp_audit_store=mcp_audit_store,
                    )
                    team_manager.set_teammate_runner(
                        TeammateTaskRunner(
                            task_store=task_store,
                            team_store=team_store,
                            executor=TaskExecutorTeammateExecutor(
                                TaskExecutor(
                                    settings=SETTINGS,
                                    tool_descriptors=registry.descriptors,
                                    tool_hooks=tool_hooks,
                                )
                            ),
                        )
                    )
                    yield _build_graph(
                        registry.tools,
                        checkpointer,
                        store,
                        SETTINGS,
                        tool_hooks,
                        background_task_manager,
                        task_store,
                        team_manager,
                    )
                    return

                yield _build_graph(
                    [],
                    checkpointer,
                    store,
                    SETTINGS,
                    background_task_manager=background_task_manager,
                    task_store=task_store,
                    team_manager=team_manager,
                )
            finally:
                team_manager.stop_idle_loops()
