from __future__ import annotations

import os
from typing import Any

from langchain_core.tools import tool
from langchain_tavily import TavilySearch
from langchain_tavily.tavily_search import TavilySearchInput

from app.settings import MissingSettingsError


def create_web_search_tool() -> Any:
    @tool("web_search", args_schema=TavilySearchInput)
    def web_search(**kwargs: Any) -> Any:
        """Search the web for current, external information."""
        if not os.getenv("TAVILY_API_KEY", "").strip():
            raise MissingSettingsError(("TAVILY_API_KEY",))
        return TavilySearch().invoke(kwargs)

    return web_search
