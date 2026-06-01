from __future__ import annotations

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from typing_extensions import Annotated, TypedDict


class AgentState(TypedDict, total=False):
    messages: Annotated[list[AnyMessage], add_messages]
    web_search_enabled: bool
    dlubal_knowledge_enabled: bool
    dlubal_rag_query: str | None
    dlubal_rag_attempts: int
    dlubal_rag_results: list[dict]
    dlubal_rag_status: str | None
    dlubal_rag_error: str | None
    rfem_mcp_enabled: bool
    last_knowledge_results: list[dict]
    pending_tool_approval: dict
    agent_todos: list[dict]
    todo_rounds_since_update: int
