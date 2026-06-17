from __future__ import annotations

import sys
from types import SimpleNamespace

from app.integrations.web_search import build_web_search_tools


def test_build_web_search_tools_returns_named_tools(monkeypatch):
    class FakeTavilySearch:
        name = "tavily_search"

        def __init__(self, **kwargs):
            self.kwargs = kwargs

    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test")
    monkeypatch.setitem(
        sys.modules,
        "langchain_tavily",
        SimpleNamespace(TavilySearch=FakeTavilySearch),
    )

    tools = build_web_search_tools()

    assert tools
    assert all(getattr(item, "name", "") for item in tools)
