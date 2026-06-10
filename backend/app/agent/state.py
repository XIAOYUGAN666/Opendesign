from __future__ import annotations

from typing import Any

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from typing_extensions import Annotated, TypedDict


class AgentState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    web_search_enabled: bool
    dlubal_knowledge_enabled: bool
    knowledge_selected_source_ids: list[str]
    knowledge_query: str | None
    knowledge_attempts: int
    knowledge_results: list[dict]
    knowledge_status: str | None
    knowledge_error: str | None
    mcp: dict
    mcp_enabled_servers: list[str]
    last_knowledge_results: list[dict]
    pending_tool_approval: dict
    agent_todos: list[dict]
    agent_tasks: list[dict]
    background_tasks: list[dict]
    background_notifications: list[str]
    team_thread_id: str
    team_members: list[dict]
    team_messages: list[dict]
    team_notifications: list[str]
    team_protocols: list[dict]
    execution_cwd: str
    team_agent_name: str
    team_current_task_id: str
    todo_rounds_since_update: int
    context_summary: str
    model_selection: dict
    selected_model: dict
    model_trace: list[dict]
    pending_attachments: list[dict]
    pending_attachment_reads: list[dict]
    message_attachments: list[dict]
    thread_attachments_snapshot: list[dict]
    conversation: dict[str, Any]
    runtime: dict[str, Any]
    harness: dict[str, Any]
    model: dict[str, Any]
    tools: dict[str, Any]
    extensions: dict[str, Any]
    planning: dict[str, Any]
    memory: dict[str, Any]
    context: dict[str, Any]
    knowledge: dict[str, Any]
    tasks: dict[str, Any]
    ui: dict[str, Any]
