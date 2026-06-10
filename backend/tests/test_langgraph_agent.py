from __future__ import annotations

import asyncio
import contextlib
from types import SimpleNamespace

from blockbuster import blockbuster_ctx
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import StructuredTool

from app.agent import graph as agent_graph
from app.agent import nodes as agent_nodes
from app.agent.runtime.recovery import CONTINUATION_PROMPT
from app.agent.tools.compact import COMPACT_TOOL_NAME, build_compact_tool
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


def test_agent_state_records_manual_selected_model(monkeypatch):
    captured_model_names: list[str] = []

    class CapturingRunnable:
        async def ainvoke(self, messages):
            return AIMessage(content="Manual model answer.")

    def fake_build_model(model_name, settings, *, output_token_limit=None):
        captured_model_names.append(model_name)
        return object()

    def fake_bind_tools(model, tools):
        return CapturingRunnable()

    settings = SimpleNamespace(
        default_model="mock:assistant",
        model_policy={
            "default_model": "mock:assistant",
            "complex_model": "mock:assistant",
            "fallback_models": [],
            "complexity": {"input_chars_threshold": 120},
        },
        model_retry_policy={
            "max_retries": 0,
            "initial_delay": 0,
            "backoff_factor": 1,
            "max_delay": 0,
        },
        model_auto_fallback=False,
        context_policy={},
    )

    monkeypatch.setenv("DEEPSEEK_API_KEY", "ds-test")
    monkeypatch.setattr(agent_nodes, "build_model", fake_build_model)
    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=settings)

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [HumanMessage(content="你好")],
                "model_selection": {
                    "mode": "manual",
                    "model_id": "deepseek:deepseek-v4-pro",
                },
            },
            {"configurable": {"thread_id": "manual-model-thread"}},
        )
    )

    assert captured_model_names == ["deepseek:deepseek-v4-pro"]
    assert result["selected_model"] == {
        "id": "deepseek:deepseek-v4-pro",
        "provider": "deepseek",
        "model": "deepseek-v4-pro",
        "reason": "manual",
    }
    assert result["model_trace"] == [
        {
            "id": "deepseek:deepseek-v4-pro",
            "provider": "deepseek",
            "model": "deepseek-v4-pro",
            "reason": "manual",
            "status": "success",
        }
    ]


def test_agent_state_records_model_fallback_trace(monkeypatch):
    captured_model_names: list[str] = []

    class FailingRunnable:
        async def ainvoke(self, messages):
            raise RuntimeError("transient failure")

    class SuccessfulRunnable:
        async def ainvoke(self, messages):
            return AIMessage(content="Fallback answer.")

    def fake_build_model(model_name, settings, *, output_token_limit=None):
        captured_model_names.append(model_name)
        return {"model_name": model_name}

    def fake_bind_tools(model, tools):
        if model["model_name"] == "mock:first":
            return FailingRunnable()
        return SuccessfulRunnable()

    settings = SimpleNamespace(
        default_model="mock:first",
        model_policy={
            "default_model": "mock:first",
            "complex_model": "mock:first",
            "fallback_models": ["mock:second"],
            "complexity": {"input_chars_threshold": 120},
        },
        model_retry_policy={
            "max_retries": 0,
            "initial_delay": 0,
            "backoff_factor": 1,
            "max_delay": 0,
        },
        model_auto_fallback=True,
        context_policy={},
    )

    monkeypatch.setattr(agent_nodes, "build_model", fake_build_model)
    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=settings)

    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="Use fallback")]},
            {"configurable": {"thread_id": "fallback-model-thread"}},
        )
    )

    assert captured_model_names == ["mock:first", "mock:second"]
    assert result["selected_model"] == {
        "id": "mock:second",
        "provider": "mock",
        "model": "second",
        "reason": "fallback",
    }
    assert result["model_trace"] == [
        {
            "id": "mock:first",
            "provider": "mock",
            "model": "first",
            "reason": "auto-complex",
            "status": "error",
            "error": "transient failure",
        },
        {
            "id": "mock:second",
            "provider": "mock",
            "model": "second",
            "reason": "fallback",
            "status": "success",
        },
    ]


def test_agent_model_input_applies_context_compaction_policy(monkeypatch, tmp_path):
    captured_messages: list[list] = []

    class CapturingRunnable:
        async def ainvoke(self, messages):
            captured_messages.append(messages)
            return AIMessage(content="Compacted answer.")

    def fake_bind_tools(model, tools):
        return CapturingRunnable()

    settings = SimpleNamespace(
        default_model="mock:assistant",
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
        context_policy={
            "tool_result_budget_chars": 40,
            "large_tool_result_threshold_chars": 20,
            "persisted_preview_chars": 8,
            "tool_results_dir": tmp_path / "tool-results",
        },
    )

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=settings)

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [
                    HumanMessage(content="Inspect tool output"),
                    ToolMessage(
                        content="A" * 60,
                        name="read_file",
                        tool_call_id="tool-call-1",
                    ),
                    ToolMessage(
                        content="small",
                        name="glob",
                        tool_call_id="tool-call-2",
                    ),
                ]
            },
            {"configurable": {"thread_id": "context-compaction-thread"}},
        )
    )

    tool_messages = [
        message for message in captured_messages[0] if isinstance(message, ToolMessage)
    ]
    assert result["messages"][-1].content == "Compacted answer."
    assert tool_messages[0].content.startswith("<persisted-output>")
    assert "Preview:\nAAAAAAAA" in tool_messages[0].content
    assert tool_messages[1].content == "small"


def test_agent_reactive_compacts_once_after_prompt_too_long(monkeypatch):
    captured_messages: list[list] = []

    class FailingOnceRunnable:
        def __init__(self) -> None:
            self.calls = 0

        async def ainvoke(self, messages):
            self.calls += 1
            captured_messages.append(messages)
            if self.calls == 1:
                raise RuntimeError("prompt_too_long")
            return AIMessage(content="Recovered after reactive compact.")

    runnable = FailingOnceRunnable()

    def fake_bind_tools(model, tools):
        return runnable

    settings = SimpleNamespace(
        default_model="mock:assistant",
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
        context_policy={"reactive_tail_messages": 1},
    )

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=settings)

    result = asyncio.run(
        graph.ainvoke(
            {
                "messages": [
                    HumanMessage(content="old context"),
                    HumanMessage(content="important latest request"),
                ]
            },
            {"configurable": {"thread_id": "reactive-compact-thread"}},
        )
    )

    second_call_content = "\n".join(str(message.content) for message in captured_messages[1])
    assert result["messages"][-1].content == "Recovered after reactive compact."
    assert runnable.calls == 2
    assert "[Reactive compact]" in second_call_content
    assert "old context" in second_call_content
    assert "important latest request" in second_call_content


def test_agent_retries_same_input_after_output_token_limit(monkeypatch):
    captured_messages: list[list] = []

    class TruncatedThenFinalRunnable:
        def __init__(self) -> None:
            self.calls = 0

        async def ainvoke(self, messages):
            self.calls += 1
            captured_messages.append(messages)
            if self.calls == 1:
                return AIMessage(
                    content="partial answer",
                    response_metadata={"finish_reason": "length"},
                )
            return AIMessage(content="complete answer")

    runnable = TruncatedThenFinalRunnable()

    def fake_bind_tools(model, tools):
        return runnable

    settings = SimpleNamespace(
        default_model="mock:assistant",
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
        context_policy={},
    )

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=settings)

    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="Write a long answer")]},
            {"configurable": {"thread_id": "output-limit-thread"}},
        )
    )

    second_call_content = "\n".join(str(message.content) for message in captured_messages[1])
    assert runnable.calls == 2
    assert result["messages"][-1].content == "complete answer"
    assert "partial answer" not in second_call_content


def test_agent_continues_after_repeated_output_token_limit(monkeypatch):
    captured_messages: list[list] = []

    class RepeatedTruncationRunnable:
        def __init__(self) -> None:
            self.calls = 0

        async def ainvoke(self, messages):
            self.calls += 1
            captured_messages.append(messages)
            if self.calls == 1:
                return AIMessage(
                    content="discarded first partial",
                    response_metadata={"finish_reason": "length"},
                )
            if self.calls == 2:
                return AIMessage(
                    content="kept partial",
                    response_metadata={"stop_reason": "max_tokens"},
                )
            return AIMessage(content="finished")

    runnable = RepeatedTruncationRunnable()

    def fake_bind_tools(model, tools):
        return runnable

    settings = SimpleNamespace(
        default_model="mock:assistant",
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
        context_policy={},
    )

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([], settings=settings)

    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="Write an even longer answer")]},
            {"configurable": {"thread_id": "output-continuation-thread"}},
        )
    )

    third_call_content = "\n".join(str(message.content) for message in captured_messages[2])
    assert runnable.calls == 3
    assert "kept partial" in result["messages"][-1].content
    assert "finished" in result["messages"][-1].content
    assert "discarded first partial" not in result["messages"][-1].content
    assert "kept partial" in third_call_content
    assert CONTINUATION_PROMPT in third_call_content


def test_make_graph_loads_tools_from_runtime_registry(monkeypatch):
    tool = StructuredTool.from_function(
        func=lambda query: query,
        name="mcp__docs__get_member",
        description="Read member data",
    )
    calls: list[str] = []

    @contextlib.asynccontextmanager
    async def fake_context(value):
        yield value

    async def fake_build_runtime_tool_registry(settings, team_manager=None):
        calls.append("registry")
        assert team_manager is not None
        return ToolRegistry.from_tools([tool])

    def fake_build_runtime_tool_hook_registry(
        registry,
        settings,
        background_task_manager=None,
        mcp_audit_store=None,
    ):
        calls.append("hooks")
        assert background_task_manager is not None
        assert mcp_audit_store is not None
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
        lambda tools,
        checkpointer,
            store,
            settings,
            tool_hooks=None,
            background_task_manager=None,
            task_store=None,
            team_manager=None: {
                "tools": list(tools),
                "tool_hooks": tool_hooks,
                "background_task_manager": background_task_manager,
                "task_store": task_store,
                "team_manager": team_manager,
            },
        )

    async def run():
        async with agent_graph.make_graph(SimpleNamespace(execution_runtime=True)) as graph:
            return graph

    graph = asyncio.run(run())

    assert graph["tools"] == [tool]
    assert graph["tool_hooks"] == "tool-hooks"
    assert graph["background_task_manager"] is not None
    assert graph["task_store"] is not None
    assert graph["team_manager"] is not None
    assert graph["team_manager"].task_store is graph["task_store"]
    assert calls == ["registry", "hooks"]


def test_make_graph_initializes_runtime_tool_hooks_without_blocking_event_loop(
    monkeypatch,
    tmp_path,
):
    tool = StructuredTool.from_function(
        func=lambda query: query,
        name="mcp__docs__get_member",
        description="Read member data",
    )

    @contextlib.asynccontextmanager
    async def fake_context(value):
        yield value

    async def fake_build_runtime_tool_registry(settings, team_manager=None):
        assert team_manager is not None
        return ToolRegistry.from_tools([tool])

    monkeypatch.setattr(
        agent_graph,
        "SETTINGS",
        SimpleNamespace(
            admin_db_path=tmp_path / "admin.sqlite",
            background_task_db_path=tmp_path / "background.sqlite",
            task_system_db_path=tmp_path / "tasks.sqlite",
            team_db_path=tmp_path / "team.sqlite",
        ),
    )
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
        "_build_graph",
        lambda tools,
        checkpointer,
            store,
            settings,
            tool_hooks=None,
            background_task_manager=None,
            task_store=None,
            team_manager=None: {
                "tools": list(tools),
                "tool_hooks": tool_hooks,
            },
    )

    async def run():
        with blockbuster_ctx():
            async with agent_graph.make_graph(SimpleNamespace(execution_runtime=True)) as graph:
                return graph

    graph = asyncio.run(run())

    assert graph["tools"] == [tool]
    assert graph["tool_hooks"] is not None


def test_build_tool_node_wires_async_tool_hooks():
    tool = StructuredTool.from_function(
        func=lambda query: query,
        name="mcp__docs__get_member",
        description="Read member data",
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


def test_build_graph_executes_compact_tool_and_returns_to_agent(monkeypatch):
    compact_tool = build_compact_tool()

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
                            "name": COMPACT_TOOL_NAME,
                            "args": {"focus": "preserve original goal"},
                            "id": "compact-call-1",
                        }
                    ],
                )
            content = "\n".join(str(message.content) for message in messages)
            assert "已压缩上下文摘要" in content
            assert "Original goal: keep context small." in content
            return AIMessage(content="Compacted final answer.")

    parent_runnable = ParentRunnable()
    captured_tool_names: list[list[str]] = []

    def fake_bind_tools(model, tools):
        captured_tool_names.append([tool.name for tool in tools])
        return parent_runnable

    monkeypatch.setattr(agent_nodes, "bind_tools", fake_bind_tools)
    graph = agent_graph._build_graph([compact_tool])

    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="Original goal: keep context small.")]},
            {"configurable": {"thread_id": "compact-graph-thread"}},
        )
    )

    assert result["messages"][-1].content == "Compacted final answer."
    assert parent_runnable.calls == 2
    assert captured_tool_names == [[COMPACT_TOOL_NAME], [COMPACT_TOOL_NAME]]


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


def test_system_messages_include_compacted_context_summary():
    messages = agent_nodes.build_system_messages(
        {
            "todo_rounds_since_update": 0,
            "context_summary": "[Compacted context summary]\n- User: original goal",
        },
        memory_context="",
    )

    content = "\n".join(str(message.content) for message in messages)
    assert "已压缩上下文摘要" in content
    assert "original goal" in content
