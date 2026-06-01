from __future__ import annotations

import asyncio
import contextlib
from types import SimpleNamespace

from langchain_core.messages import HumanMessage
from langchain_core.tools import StructuredTool

from app.agent import graph as agent_graph
from app.agent.tool_registry import ToolRegistry


def test_build_graph_invokes_explicit_langgraph_mock_agent(monkeypatch, tmp_path):
    monkeypatch.setattr(
        agent_graph,
        "SETTINGS",
        SimpleNamespace(
            default_model="mock:assistant",
            checkpoint_db_path=tmp_path / "checkpoints.sqlite",
            model_policy={
                "default_model": "mock:assistant",
                "complex_model": "mock:assistant",
                "fallback_models": ["mock:assistant"],
                "complexity": {"input_chars_threshold": 120},
            },
            model_retry_policy={
                "max_retries": 0,
                "initial_delay": 0,
                "backoff_factor": 1,
                "max_delay": 0,
            },
            model_auto_fallback=False,
        ),
    )

    graph = agent_graph._build_graph([])
    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="你好")]},
            {"configurable": {"thread_id": "test-thread"}},
        )
    )

    assert result["messages"][-1].content.startswith("这是 mock 模型响应")


def test_make_graph_loads_tools_from_runtime_registry(monkeypatch):
    tool = StructuredTool.from_function(
        func=lambda query: query,
        name="rfem_get_member",
        description="Read RFEM member data",
    )
    calls: list[str] = []

    @contextlib.asynccontextmanager
    async def fake_context(value):
        yield value

    async def fake_build_runtime_tool_registry(settings):
        calls.append("registry")
        return ToolRegistry.from_tools([tool])

    def fake_build_runtime_tool_hook_registry(registry, settings):
        calls.append("hooks")
        return "tool-hooks"

    monkeypatch.setattr(
        agent_graph,
        "open_sqlite_checkpointer",
        lambda settings: fake_context("checkpointer"),
    )
    monkeypatch.setattr(
        agent_graph,
        "open_sqlite_store",
        lambda settings: fake_context("store"),
    )
    monkeypatch.setattr(
        agent_graph,
        "build_runtime_tool_registry",
        fake_build_runtime_tool_registry,
        raising=False,
    )
    monkeypatch.setattr(
        agent_graph,
        "build_runtime_tool_hook_registry",
        fake_build_runtime_tool_hook_registry,
        raising=False,
    )
    monkeypatch.setattr(
        agent_graph,
        "_build_graph",
        lambda tools, checkpointer, store, settings, tool_hooks=None: {
            "tools": list(tools),
            "tool_hooks": tool_hooks,
        },
    )

    async def run():
        async with agent_graph.make_graph(SimpleNamespace(execution_runtime=True)) as graph:
            return graph

    assert asyncio.run(run()) == {"tools": [tool], "tool_hooks": "tool-hooks"}
    assert calls == ["registry", "hooks"]


def test_build_tool_node_wires_async_tool_hooks():
    tool = StructuredTool.from_function(
        func=lambda query: query,
        name="rfem_get_member",
        description="Read RFEM member data",
    )
    tool_hooks = SimpleNamespace(awrap_tool_call=lambda request, execute: execute(request))

    node = agent_graph._build_tool_node([tool], tool_hooks=tool_hooks)

    assert node._awrap_tool_call is tool_hooks.awrap_tool_call
