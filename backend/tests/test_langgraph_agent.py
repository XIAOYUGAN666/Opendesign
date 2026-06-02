from __future__ import annotations

import asyncio
import contextlib
from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool

from app.agent import graph as agent_graph
from app.agent import nodes as agent_nodes
from app.agent.tools.registry import ToolRegistry
from app.agent.tools.skills import LOAD_SKILL_TOOL_NAME, SkillRegistry, build_load_skill_tool
from app.agent.tools.tasks import TASK_TOOL_NAME, TaskExecutor, build_task_tool
from app.agent.tools.todos import TODO_WRITE_TOOL_NAME


def test_agent_internals_are_grouped_into_subpackages():
    from app.agent.rag.knowledge import route_after_knowledge_selection
    from app.agent.runtime.modeling import build_model
    from app.agent.tools.registry import ToolRegistry as GroupedToolRegistry

    assert route_after_knowledge_selection is not None
    assert build_model is not None
    assert GroupedToolRegistry is ToolRegistry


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


def test_build_graph_executes_task_tool_and_returns_to_parent_agent(monkeypatch):
    class ChildModel:
        async def ainvoke(self, messages):
            assert any(
                isinstance(message, HumanMessage) and message.content == "Search local facts"
                for message in messages
            )
            return AIMessage(content="Delegated summary.")

    task_tool = build_task_tool(
        TaskExecutor(
            model=ChildModel(),
            tool_descriptors=[],
            max_turns=2,
        )
    )

    class ParentRunnable:
        def __init__(self) -> None:
            self.calls = 0

        async def ainvoke(self, messages):
            self.calls += 1
            if self.calls == 1:
                return AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": TASK_TOOL_NAME,
                            "args": {"description": "Search local facts"},
                            "id": "task-call-1",
                        }
                    ],
                )
            assert any(
                isinstance(message, ToolMessage)
                and message.name == TASK_TOOL_NAME
                and message.content == "Delegated summary."
                for message in messages
            )
            return AIMessage(content="Parent final answer.")

    parent_runnable = ParentRunnable()
    captured_tool_names: list[list[str]] = []

    def fake_bind_tools(model, tools):
        captured_tool_names.append([tool.name for tool in tools])
        return parent_runnable

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([task_tool])

    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="Use task to inspect facts")]},
            {"configurable": {"thread_id": "task-graph-thread"}},
        )
    )

    assert result["messages"][-1].content == "Parent final answer."
    assert parent_runnable.calls == 2
    assert captured_tool_names == [[TASK_TOOL_NAME], [TASK_TOOL_NAME]]


def test_build_graph_executes_load_skill_tool_and_returns_to_agent(monkeypatch, tmp_path):
    skill_dir = tmp_path / "skills" / "code-review"
    skill_dir.mkdir(parents=True)
    (skill_dir / "SKILL.md").write_text(
        """---
name: code-review
description: Review code carefully.
---
# Code Review

Full review instructions.
""",
        encoding="utf-8",
    )
    load_skill_tool = build_load_skill_tool(SkillRegistry(tmp_path / "skills"))

    class ParentRunnable:
        def __init__(self) -> None:
            self.calls = 0

        async def ainvoke(self, messages):
            self.calls += 1
            if self.calls == 1:
                return AIMessage(
                    content="",
                    tool_calls=[
                        {
                            "name": LOAD_SKILL_TOOL_NAME,
                            "args": {"name": "code-review"},
                            "id": "skill-call-1",
                        }
                    ],
                )
            assert any(
                isinstance(message, ToolMessage)
                and message.name == LOAD_SKILL_TOOL_NAME
                and "Full review instructions." in message.content
                for message in messages
            )
            return AIMessage(content="Skill-aware final answer.")

    parent_runnable = ParentRunnable()
    captured_tool_names: list[list[str]] = []

    def fake_bind_tools(model, tools):
        captured_tool_names.append([tool.name for tool in tools])
        return parent_runnable

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([load_skill_tool])

    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="Load the review skill")]},
            {"configurable": {"thread_id": "skill-graph-thread"}},
        )
    )

    assert result["messages"][-1].content == "Skill-aware final answer."
    assert parent_runnable.calls == 2
    assert captured_tool_names == [[LOAD_SKILL_TOOL_NAME], [LOAD_SKILL_TOOL_NAME]]


def test_todo_round_count_increments_after_non_todo_tool_message():
    state = {
        "messages": [
            ToolMessage(
                content="tool result",
                name="search_dlubal_knowledge",
                tool_call_id="tool-call-1",
            )
        ],
        "todo_rounds_since_update": 2,
    }

    assert agent_nodes.next_todo_round_count(state) == 3


def test_todo_round_count_stays_reset_after_todo_write_tool_message():
    state = {
        "messages": [
            ToolMessage(
                content="Updated 1 tasks",
                name=TODO_WRITE_TOOL_NAME,
                tool_call_id="todo-call-1",
            )
        ],
        "todo_rounds_since_update": 0,
    }

    assert agent_nodes.next_todo_round_count(state) == 0


def test_todo_reminder_system_message_is_added_after_stale_todos():
    messages = agent_nodes.build_system_messages(
        {"todo_rounds_since_update": agent_nodes.TODO_REMINDER_THRESHOLD},
        memory_context="",
    )

    assert isinstance(messages[-1], SystemMessage)
    assert TODO_WRITE_TOOL_NAME in str(messages[-1].content)


def test_web_search_enabled_system_message_requires_search_for_current_info():
    messages = agent_nodes.build_system_messages(
        {
            "web_search_enabled": True,
            "todo_rounds_since_update": 0,
        },
        memory_context="",
    )

    content = "\n".join(str(message.content) for message in messages)
    assert "联网搜索已开启" in content
    assert "天气" in content
    assert "必须先调用联网搜索工具" in content


def test_system_prompt_mentions_task_for_complex_subtasks():
    messages = agent_nodes.build_system_messages(
        {"todo_rounds_since_update": 0},
        memory_context="",
    )

    content = "\n".join(str(message.content) for message in messages)
    assert "task" in content
    assert "子任务" in content
    assert "只接收结论" in content


def test_system_messages_include_skill_catalog_without_full_skill_body():
    messages = agent_nodes.build_system_messages(
        {"todo_rounds_since_update": 0},
        memory_context="",
        skill_catalog="- code-review: Review code carefully.",
    )

    content = "\n".join(str(message.content) for message in messages)
    assert "可用技能目录" in content
    assert "code-review" in content
    assert LOAD_SKILL_TOOL_NAME in content
    assert "Full review instructions." not in content
