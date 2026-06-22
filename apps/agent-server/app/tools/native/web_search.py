from __future__ import annotations

import os
from typing import Any

from langchain_tavily import TavilySearch

from app.settings import MissingSettingsError


def create_web_search_tool() -> Any:
    if not os.getenv("TAVILY_API_KEY", "").strip():
        raise MissingSettingsError(("TAVILY_API_KEY",))
    return TavilySearch()
