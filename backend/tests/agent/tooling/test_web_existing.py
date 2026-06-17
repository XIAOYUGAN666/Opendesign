from __future__ import annotations

import sys
from types import SimpleNamespace


def test_build_web_search_tools_uses_langchain_tavily(monkeypatch):
    calls = []

    class FakeTavilySearch:
        name = "tavily_search"

        def __init__(self, **kwargs):
            calls.append(kwargs)

    monkeypatch.setenv("TAVILY_API_KEY", "tvly-test")
    monkeypatch.setitem(
        sys.modules,
        "langchain_tavily",
        SimpleNamespace(TavilySearch=FakeTavilySearch),
    )

    from app.integrations.web_search import build_web_search_tools

    tools = build_web_search_tools()

    assert len(tools) == 1
    assert tools[0].name == "tavily_search"
    assert calls == [
        {
            "max_results": 5,
            "topic": "general",
            "include_answer": False,
            "include_raw_content": False,
            "search_depth": "advanced",
        }
    ]


def test_build_web_search_tools_ignores_placeholder_key(monkeypatch):
    monkeypatch.setenv("TAVILY_API_KEY", "YOUR_TAVILY_API_KEY")

    from app.integrations.web_search import build_web_search_tools

    assert build_web_search_tools() == []
