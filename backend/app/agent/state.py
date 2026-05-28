from __future__ import annotations

from langchain_core.messages import AnyMessage
from langgraph.graph.message import add_messages
from typing_extensions import Annotated, TypedDict


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    web_search_enabled: bool
    dlubal_knowledge_enabled: bool
    rfem_mcp_enabled: bool
    last_knowledge_results: list[dict]
    pending_tool_approval: dict
