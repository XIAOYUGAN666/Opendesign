from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.messages import AIMessage, HumanMessage

from app.agent import graph as agent_graph
from app.agent import nodes as agent_nodes
from app.agent.nodes import build_team_notifications_node
from app.agent.prompting import PromptAssemblyContext, assemble_system_prompt
from app.agent.runtime.task_system import AgentTaskStore
from app.agent.runtime.team import AgentTeamManager, AgentTeamStore


def test_team_notifications_enter_prompt_without_message_pollution(tmp_path) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    store.send_message(
        thread_id="thread-a",
        from_agent="alice",
        to_agent="lead",
        content="Found the API boundary.",
        msg_type="result",
    )
    node = build_team_notifications_node(manager)

    update = node(
        {"messages": [], "team_notifications": ["old"]},
        SimpleNamespace(config={"configurable": {"thread_id": "thread-a"}}),
    )

    assert update["messages"] == []
    assert update["team_thread_id"] == "thread-a"
    assert len(update["team_notifications"]) == 1
    assert "<team_message>" in update["team_notifications"][0]
    assert update["team_messages"][0]["from_agent"] == "alice"

    prompt = assemble_system_prompt(
        PromptAssemblyContext(
            state={
                "team_notifications": update["team_notifications"],
                "todo_rounds_since_update": 0,
            }
        )
    )
    content = "\n".join(str(message.content) for message in prompt.messages)
    assert "队友消息" in content
    assert "Found the API boundary." in content


def test_team_protocols_enter_prompt_without_message_pollution(tmp_path) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    request = manager.request_shutdown(thread_id="thread-a", teammate="alice")
    store.send_message(
        thread_id="thread-a",
        from_agent="alice",
        to_agent="lead",
        content="Shutdown complete.",
        msg_type="shutdown_response",
        metadata={"request_id": request.request_id, "approve": True},
    )
    node = build_team_notifications_node(manager)

    update = node(
        {"messages": [], "team_notifications": []},
        SimpleNamespace(config={"configurable": {"thread_id": "thread-a"}}),
    )

    assert update["messages"] == []
    assert update["team_protocols"][0]["request_id"] == request.request_id
    assert update["team_protocols"][0]["status"] == "approved"

    prompt = assemble_system_prompt(
        PromptAssemblyContext(
            state={
                "team_protocols": update["team_protocols"],
                "todo_rounds_since_update": 0,
            }
        )
    )
    content = "\n".join(str(message.content) for message in prompt.messages)
    assert "团队协议状态" in content
    assert request.request_id in content
    assert "approved" in content


def test_build_graph_injects_team_notifications_into_model(monkeypatch, tmp_path):
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    store.send_message(
        thread_id="team-graph-thread",
        from_agent="alice",
        to_agent="lead",
        content="Reviewed the team graph edge.",
        msg_type="result",
    )
    captured_messages: list[list] = []

    class CapturingRunnable:
        async def ainvoke(self, messages):
            captured_messages.append(messages)
            return AIMessage(content="Saw team notification.")

    monkeypatch.setattr(
        agent_nodes,
        "bind_tools",
        lambda model, tools: CapturingRunnable(),
    )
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

    graph = agent_graph._build_graph([], settings=settings, team_manager=manager)
    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="继续")]},
            {"configurable": {"thread_id": "team-graph-thread"}},
        )
    )

    model_input = "\n".join(str(message.content) for message in captured_messages[0])
    assert "Reviewed the team graph edge." in model_input
    assert result["messages"][-1].content == "Saw team notification."
    assert result["team_thread_id"] == "team-graph-thread"
    assert result["team_messages"][0]["from_agent"] == "alice"


def test_build_graph_refreshes_persistent_task_snapshot(monkeypatch, tmp_path):
    task_store = AgentTaskStore(tmp_path / "tasks.sqlite")
    task = task_store.create_task(subject="Claim work from idle runner.")
    task_store.claim_task(task.id, owner="alice")

    class CapturingRunnable:
        async def ainvoke(self, messages):
            return AIMessage(content="Saw task snapshot.")

    monkeypatch.setattr(
        agent_nodes,
        "bind_tools",
        lambda model, tools: CapturingRunnable(),
    )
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

    graph = agent_graph._build_graph([], settings=settings, task_store=task_store)
    result = asyncio.run(
        graph.ainvoke(
            {"messages": [HumanMessage(content="继续")]},
            {"configurable": {"thread_id": "team-graph-thread"}},
        )
    )

    assert result["messages"][-1].content == "Saw task snapshot."
    assert result["agent_tasks"][0]["id"] == task.id
    assert result["agent_tasks"][0]["status"] == "in_progress"
    assert result["agent_tasks"][0]["owner"] == "alice"
