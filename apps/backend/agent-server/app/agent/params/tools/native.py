from __future__ import annotations

from typing import Any

from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from pydantic import BaseModel, ConfigDict, Field

from app.agent.params.tools.environment import (
    MissingToolEnvironmentError,
    load_tool_environment,
)


class WebSearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    query: str = Field(description="Search query for current external information.")


@tool("web_search", args_schema=WebSearchInput)
def web_search(query: str) -> Any:
    """Search the web for current, external information.

    Args:
        query: Search query for current external information.
    """
    if not load_tool_environment().tavily_api_key:
        raise MissingToolEnvironmentError(("TAVILY_API_KEY",))
    return TavilySearch(
        max_results=5,
        topic="general",
        search_depth="basic",
    ).invoke({"query": query})


def create_native_tools() -> list:
    if not load_tool_environment().tavily_api_key:
        return []
    return [web_search]
