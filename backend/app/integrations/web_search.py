from __future__ import annotations

import os
from typing import Any


def build_web_search_tools() -> list[Any]:
    api_key = os.getenv("TAVILY_API_KEY", "").strip()
    if not api_key or api_key == "YOUR_TAVILY_API_KEY":
        return []

    from langchain_tavily import TavilySearch

    return [
        TavilySearch(
            max_results=5,
            topic="general",
            include_answer=False,
            include_raw_content=False,
            search_depth="advanced",
        )
    ]
