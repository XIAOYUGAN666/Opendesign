from __future__ import annotations

from types import SimpleNamespace

from app.agent import graph as agent_graph
from app.agent.tools.registry import ToolRegistry


def test_agent_internals_are_grouped_into_subpackages():
    from app.agent.rag.knowledge import route_after_knowledge_selection
    from app.agent.runtime.modeling import build_model
    from app.agent.tools.registry import ToolRegistry as GroupedToolRegistry

    assert route_after_knowledge_selection is not None
    assert build_model is not None
    assert GroupedToolRegistry is ToolRegistry


def test_graph_module_exports_langgraph_server_factory() -> None:
    assert callable(agent_graph.make_graph)


def test_thread_id_from_runtime_uses_execution_info_thread_id() -> None:
    runtime = SimpleNamespace(
        execution_info=SimpleNamespace(thread_id="thread-a"),
    )

    assert agent_graph._thread_id_from_runtime(runtime) == "thread-a"


def test_thread_id_from_runtime_falls_back_to_draft_thread() -> None:
    runtime = SimpleNamespace(execution_info=None)

    assert agent_graph._thread_id_from_runtime(runtime) == "draft-thread"
