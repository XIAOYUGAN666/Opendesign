from __future__ import annotations

import os
from typing import Any

from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from langchain_tavily.tavily_search import TavilySearchInput

from app.settings import MissingSettingsError


@tool
def read_context_status() -> str:
    """Read the current mainline context acquisition status."""
    return (
        "Context acquisition is available through thread state, skills, files, memory, "
        "read-only tools, MCP read tools, and retriever tools when configured."
    )


@tool
def search_project_knowledge(query: str) -> str:
    """Search configured project knowledge sources for relevant context.

    Args:
        query: A concise search query for project or specification knowledge.
    """
    return (
        "No retriever index is configured in this local MVP. "
        "Continue with auditable assumptions and cite this tool result."
    )


@tool("web_search", args_schema=TavilySearchInput)
def web_search(**kwargs: Any) -> Any:
    """Search the web for current, external information."""
    if not os.getenv("TAVILY_API_KEY", "").strip():
        raise MissingSettingsError(("TAVILY_API_KEY",))
    return TavilySearch().invoke(kwargs)


def create_native_tools() -> list:
    return [read_context_status, search_project_knowledge, web_search]
