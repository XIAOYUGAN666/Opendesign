from __future__ import annotations

from pathlib import Path
from typing import Annotated, Any

from langchain_core.messages import ToolMessage
from langchain_core.tools import InjectedToolCallId, StructuredTool
from langgraph.prebuilt import InjectedState
from langgraph.types import Command

from app.agent.runtime.team import AgentTeamManager

TEAM_SPAWN_TEAMMATE_TOOL_NAME = "team_spawn_teammate"
TEAM_SEND_MESSAGE_TOOL_NAME = "team_send_message"
TEAM_CHECK_INBOX_TOOL_NAME = "team_check_inbox"
TEAM_REQUEST_SHUTDOWN_TOOL_NAME = "team_request_shutdown"
TEAM_REQUEST_PLAN_TOOL_NAME = "team_request_plan"
TEAM_REVIEW_PLAN_TOOL_NAME = "team_review_plan"
TEAM_REVIEW_PERMISSION_TOOL_NAME = "team_review_permission"
TEAM_TOOL_NAMES = (
    TEAM_SPAWN_TEAMMATE_TOOL_NAME,
    TEAM_SEND_MESSAGE_TOOL_NAME,
    TEAM_CHECK_INBOX_TOOL_NAME,
    TEAM_REQUEST_SHUTDOWN_TOOL_NAME,
    TEAM_REQUEST_PLAN_TOOL_NAME,
    TEAM_REVIEW_PLAN_TOOL_NAME,
    TEAM_REVIEW_PERMISSION_TOOL_NAME,
)


def default_team_db_path(settings: object | None = None) -> Path:
    configured = getattr(settings, "team_db_path", None)
    if configured is not None:
        return Path(configured)
    admin_db_path = getattr(settings, "admin_db_path", None)
    if admin_db_path is not None:
        return Path(admin_db_path).with_name("opendesign-teams.sqlite")
    return Path(".langgraph_api") / "opendesign-teams.sqlite"


def _thread_id_from_state(state: dict[str, Any]) -> str:
    thread_id = str(state.get("team_thread_id") or state.get("thread_id") or "").strip()
    if not thread_id:
        msg = "team_thread_id is required before using team tools"
        raise ValueError(msg)
    return thread_id


def _tool_command(
    *,
    manager: AgentTeamManager,
    thread_id: str,
    tool_name: str,
    tool_call_id: str,
    content: str,
    notifications: list[str] | None = None,
) -> Command:
    snapshot = manager.snapshot(thread_id=thread_id)
    return Command(
        update={
            "team_thread_id": thread_id,
            "team_members": snapshot["members"],
            "team_messages": snapshot["messages"],
            "team_protocols": snapshot["protocols"],
            "team_notifications": notifications or [],
            "messages": [
                ToolMessage(
                    content=content,
                    name=tool_name,
                    tool_call_id=tool_call_id,
                )
            ],
        }
    )


def build_team_tools(manager: AgentTeamManager) -> list[StructuredTool]:
    def team_spawn_teammate(
        name: str,
        role: str,
        prompt: str,
        state: Annotated[dict[str, Any], InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:
        """Register a named teammate for this thread and assign an initial prompt."""

        thread_id = _thread_id_from_state(state)
        result = manager.spawn_teammate(
            thread_id=thread_id,
            name=name,
            role=role,
            prompt=prompt,
        )
        content = result.message
        if not content and result.member is not None:
            content = f"Teammate '{result.member.name}' spawned as {result.member.role}"
        return _tool_command(
            manager=manager,
            thread_id=thread_id,
            tool_name=TEAM_SPAWN_TEAMMATE_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=content,
        )

    def team_send_message(
        to: str,
        content: str,
        state: Annotated[dict[str, Any], InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
        msg_type: str = "message",
    ) -> Command:
        """Send a message from the lead agent to a teammate inbox."""

        thread_id = _thread_id_from_state(state)
        manager.send_message(
            thread_id=thread_id,
            from_agent="lead",
            to_agent=to,
            content=content,
            msg_type=msg_type,
        )
        return _tool_command(
            manager=manager,
            thread_id=thread_id,
            tool_name=TEAM_SEND_MESSAGE_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=f"Sent to {to}",
        )

    def team_check_inbox(
        state: Annotated[dict[str, Any], InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:
        """Check and consume the lead agent's team inbox."""

        thread_id = _thread_id_from_state(state)
        notifications = manager.collect_notifications(thread_id=thread_id)
        if notifications:
            content = (
                f"Received {len(notifications)} team message(s).\n"
                + "\n\n".join(notifications)
            )
        else:
            content = "(team inbox empty)"
        return _tool_command(
            manager=manager,
            thread_id=thread_id,
            tool_name=TEAM_CHECK_INBOX_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=content,
            notifications=notifications,
        )

    def team_request_shutdown(
        teammate: str,
        state: Annotated[dict[str, Any], InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
        reason: str = "",
    ) -> Command:
        """Request a teammate to shut down through a tracked protocol."""

        thread_id = _thread_id_from_state(state)
        request = manager.request_shutdown(
            thread_id=thread_id,
            teammate=teammate,
            reason=reason,
        )
        return _tool_command(
            manager=manager,
            thread_id=thread_id,
            tool_name=TEAM_REQUEST_SHUTDOWN_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=f"Shutdown request sent to {teammate} ({request.request_id})",
        )

    def team_request_plan(
        teammate: str,
        task: str,
        state: Annotated[dict[str, Any], InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
    ) -> Command:
        """Ask a teammate to submit a plan for Lead review."""

        thread_id = _thread_id_from_state(state)
        manager.request_plan(
            thread_id=thread_id,
            teammate=teammate,
            task=task,
        )
        return _tool_command(
            manager=manager,
            thread_id=thread_id,
            tool_name=TEAM_REQUEST_PLAN_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=f"Asked {teammate} to submit a plan",
        )

    def team_review_plan(
        request_id: str,
        approve: bool,
        state: Annotated[dict[str, Any], InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
        feedback: str = "",
    ) -> Command:
        """Approve or reject a teammate plan approval request."""

        thread_id = _thread_id_from_state(state)
        result = manager.review_plan(
            thread_id=thread_id,
            request_id=request_id,
            approve=approve,
            feedback=feedback,
        )
        return _tool_command(
            manager=manager,
            thread_id=thread_id,
            tool_name=TEAM_REVIEW_PLAN_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=result.message or result.status,
        )

    def team_review_permission(
        request_id: str,
        approve: bool,
        state: Annotated[dict[str, Any], InjectedState],
        tool_call_id: Annotated[str, InjectedToolCallId],
        feedback: str = "",
    ) -> Command:
        """Approve or reject a teammate permission approval request."""

        thread_id = _thread_id_from_state(state)
        result = manager.review_permission(
            thread_id=thread_id,
            request_id=request_id,
            approve=approve,
            feedback=feedback,
        )
        return _tool_command(
            manager=manager,
            thread_id=thread_id,
            tool_name=TEAM_REVIEW_PERMISSION_TOOL_NAME,
            tool_call_id=tool_call_id,
            content=result.message or result.status,
        )

    return [
        StructuredTool.from_function(
            func=team_spawn_teammate,
            name=TEAM_SPAWN_TEAMMATE_TOOL_NAME,
            description=(
                "Register a named teammate with a role and initial assignment for "
                "the current LangGraph thread. Use this for complex work that "
                "benefits from a visible teammate lane."
            ),
        ),
        StructuredTool.from_function(
            func=team_send_message,
            name=TEAM_SEND_MESSAGE_TOOL_NAME,
            description="Send a message from lead to a named teammate inbox.",
        ),
        StructuredTool.from_function(
            func=team_check_inbox,
            name=TEAM_CHECK_INBOX_TOOL_NAME,
            description="Check and consume lead's team inbox for teammate messages.",
        ),
        StructuredTool.from_function(
            func=team_request_shutdown,
            name=TEAM_REQUEST_SHUTDOWN_TOOL_NAME,
            description=(
                "Request a teammate to shut down gracefully. This creates a tracked "
                "shutdown protocol request and sends shutdown_request to the teammate."
            ),
        ),
        StructuredTool.from_function(
            func=team_request_plan,
            name=TEAM_REQUEST_PLAN_TOOL_NAME,
            description="Ask a teammate to submit a plan before acting on a task.",
        ),
        StructuredTool.from_function(
            func=team_review_plan,
            name=TEAM_REVIEW_PLAN_TOOL_NAME,
            description=(
                "Approve or reject a teammate's submitted plan by request_id, "
                "optionally sending feedback."
            ),
        ),
        StructuredTool.from_function(
            func=team_review_permission,
            name=TEAM_REVIEW_PERMISSION_TOOL_NAME,
            description=(
                "Approve or reject a teammate's bubbled high-risk permission request "
                "by request_id, optionally sending feedback."
            ),
        ),
    ]
