from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Annotated

from langchain_core.messages import AIMessage, AnyMessage, ToolMessage
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from typing_extensions import TypedDict

from app.agent.runtime.team import AgentTeamManager, AgentTeamStore
from app.agent.tools.team import (
    TEAM_CHECK_INBOX_TOOL_NAME,
    TEAM_REQUEST_PLAN_TOOL_NAME,
    TEAM_REQUEST_SHUTDOWN_TOOL_NAME,
    TEAM_REVIEW_PERMISSION_TOOL_NAME,
    TEAM_REVIEW_PLAN_TOOL_NAME,
    TEAM_SEND_MESSAGE_TOOL_NAME,
    TEAM_SPAWN_TEAMMATE_TOOL_NAME,
    build_team_tools,
)


class TeamToolState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    team_thread_id: str
    team_members: list[dict]
    team_messages: list[dict]
    team_notifications: list[str]
    team_protocols: list[dict]


def test_team_send_message_updates_state_and_receiver_inbox(tmp_path: Path) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    store.register_member(
        thread_id="thread-a",
        name="alice",
        role="researcher",
        prompt="Inspect docs.",
    )

    result = _run_team_tool(
        manager,
        {
            "name": TEAM_SEND_MESSAGE_TOOL_NAME,
            "args": {"to": "alice", "content": "Please inspect docs."},
            "id": "team-send-1",
        },
    )

    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TEAM_SEND_MESSAGE_TOOL_NAME
    assert "Sent to alice" in str(tool_message.content)
    assert result["team_messages"][0]["from_agent"] == "lead"
    assert result["team_messages"][0]["to_agent"] == "alice"
    inbox = store.consume_inbox(thread_id="thread-a", agent_name="alice")
    assert len(inbox) == 1
    assert inbox[0].content == "Please inspect docs."


def test_team_check_inbox_consumes_lead_messages_into_notifications(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    store.send_message(
        thread_id="thread-a",
        from_agent="alice",
        to_agent="lead",
        content="Schema review complete.",
        msg_type="result",
    )

    result = _run_team_tool(
        manager,
        {
            "name": TEAM_CHECK_INBOX_TOOL_NAME,
            "args": {},
            "id": "team-check-1",
        },
    )

    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TEAM_CHECK_INBOX_TOOL_NAME
    assert "alice" in str(tool_message.content)
    assert len(result["team_notifications"]) == 1
    assert "<team_message>" in result["team_notifications"][0]
    assert "Schema review complete." in result["team_notifications"][0]
    assert store.consume_inbox(thread_id="thread-a", agent_name="lead") == []


def test_team_spawn_teammate_registers_member_and_assignment(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)

    result = _run_team_tool(
        manager,
        {
            "name": TEAM_SPAWN_TEAMMATE_TOOL_NAME,
            "args": {
                "name": "alice",
                "role": "backend reviewer",
                "prompt": "Review backend team runtime.",
            },
            "id": "team-spawn-1",
        },
    )

    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TEAM_SPAWN_TEAMMATE_TOOL_NAME
    assert "alice" in str(tool_message.content)
    assert result["team_members"][0]["name"] == "alice"
    assert result["team_members"][0]["role"] == "backend reviewer"
    assignment = store.consume_inbox(thread_id="thread-a", agent_name="alice")[0]
    assert assignment.msg_type == "task_assignment"
    assert assignment.content == "Review backend team runtime."


def test_team_request_shutdown_tracks_protocol_and_teammate_inbox(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    store.register_member(
        thread_id="thread-a",
        name="alice",
        role="reviewer",
        prompt="Review docs.",
    )

    result = _run_team_tool(
        manager,
        {
            "name": TEAM_REQUEST_SHUTDOWN_TOOL_NAME,
            "args": {"teammate": "alice", "reason": "The review is complete."},
            "id": "team-shutdown-1",
        },
    )

    tool_message = result["messages"][-1]
    assert isinstance(tool_message, ToolMessage)
    assert tool_message.name == TEAM_REQUEST_SHUTDOWN_TOOL_NAME
    assert result["team_protocols"][0]["type"] == "shutdown"
    assert result["team_protocols"][0]["status"] == "pending"
    request_id = result["team_protocols"][0]["request_id"]
    teammate_inbox = store.consume_inbox(thread_id="thread-a", agent_name="alice")
    assert teammate_inbox[0].msg_type == "shutdown_request"
    assert teammate_inbox[0].metadata["request_id"] == request_id


def test_team_check_inbox_routes_protocol_response_before_notifications(
    tmp_path: Path,
) -> None:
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

    result = _run_team_tool(
        manager,
        {
            "name": TEAM_CHECK_INBOX_TOOL_NAME,
            "args": {},
            "id": "team-check-protocol-1",
        },
    )

    assert result["team_protocols"][0]["status"] == "approved"
    assert result["team_protocols"][0]["response_content"] == "Shutdown complete."
    assert request.request_id in result["team_notifications"][0]


def test_team_review_plan_updates_protocol_and_sends_response(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    request = manager.submit_plan(
        thread_id="thread-a",
        from_agent="bob",
        plan="Refactor auth in two steps.",
    )

    result = _run_team_tool(
        manager,
        {
            "name": TEAM_REVIEW_PLAN_TOOL_NAME,
            "args": {
                "request_id": request.request_id,
                "approve": True,
                "feedback": "Proceed.",
            },
            "id": "team-review-plan-1",
        },
    )

    assert result["team_protocols"][0]["status"] == "approved"
    teammate_inbox = store.consume_inbox(thread_id="thread-a", agent_name="bob")
    assert teammate_inbox[0].msg_type == "plan_approval_response"
    assert teammate_inbox[0].metadata["request_id"] == request.request_id
    assert teammate_inbox[0].metadata["approve"] is True


def test_team_review_permission_updates_protocol_and_sends_response(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)
    request = manager.submit_permission_request(
        thread_id="thread-a",
        from_agent="alice",
        tool_name="mcp__design__create_member",
        args={"member_id": 7},
        reason="Need to create a member.",
    )

    result = _run_team_tool(
        manager,
        {
            "name": TEAM_REVIEW_PERMISSION_TOOL_NAME,
            "args": {
                "request_id": request.request_id,
                "approve": False,
                "feedback": "Wait for user confirmation.",
            },
            "id": "team-review-permission-1",
        },
    )

    assert result["team_protocols"][0]["status"] == "rejected"
    teammate_inbox = store.consume_inbox(thread_id="thread-a", agent_name="alice")
    assert teammate_inbox[0].msg_type == "permission_approval_response"
    assert teammate_inbox[0].metadata["request_id"] == request.request_id
    assert teammate_inbox[0].metadata["approve"] is False


def test_team_request_plan_asks_teammate_without_creating_approval_state(
    tmp_path: Path,
) -> None:
    store = AgentTeamStore(tmp_path / "team.sqlite")
    manager = AgentTeamManager(store)

    result = _run_team_tool(
        manager,
        {
            "name": TEAM_REQUEST_PLAN_TOOL_NAME,
            "args": {"teammate": "bob", "task": "Refactor auth module."},
            "id": "team-request-plan-1",
        },
    )

    assert result["team_protocols"] == []
    teammate_inbox = store.consume_inbox(thread_id="thread-a", agent_name="bob")
    assert teammate_inbox[0].msg_type == "plan_request"
    assert "Refactor auth module." in teammate_inbox[0].content


def _run_team_tool(
    manager: AgentTeamManager,
    tool_call: dict,
) -> dict:
    builder = StateGraph(TeamToolState)
    builder.add_node("tools", ToolNode(build_team_tools(manager)))
    builder.add_edge(START, "tools")
    graph = builder.compile()
    ai_message = AIMessage(content="", tool_calls=[tool_call])
    return asyncio.run(
        graph.ainvoke(
            {
                "messages": [ai_message],
                "team_thread_id": "thread-a",
            },
            {"configurable": {"thread_id": "thread-a"}},
        )
    )
