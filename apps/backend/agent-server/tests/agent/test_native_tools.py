from __future__ import annotations

from typing import Any

import pytest
from pydantic import ValidationError

from app.agent.params.tools import MissingToolEnvironmentError
from app.agent.params.tools import native


def test_native_tools_are_empty_without_tavily_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)

    assert native.create_native_tools() == []


def test_native_tools_only_include_web_search_with_tavily_api_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")

    assert [tool.name for tool in native.create_native_tools()] == ["web_search"]


def test_removed_native_tools_are_not_exported() -> None:
    assert not hasattr(native, "read_context_status")
    assert not hasattr(native, "search_workspace_knowledge")


def test_web_search_schema_only_exposes_query() -> None:
    assert set(native.web_search.args_schema.model_fields) == {"query"}


def test_web_search_schema_rejects_model_controlled_tavily_options() -> None:
    with pytest.raises(ValidationError):
        native.web_search.args_schema.model_validate(
            {
                "query": "langchain tavily",
                "topic": "news",
                "search_depth": "advanced",
                "max_results": 20,
            }
        )


def test_web_search_requires_tavily_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)

    with pytest.raises(MissingToolEnvironmentError) as exc_info:
        native.web_search.invoke({"query": "engineering software"})

    assert exc_info.value.missing == ("TAVILY_API_KEY",)


def test_web_search_uses_fixed_tavily_options(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, Any] = {}

    class FakeTavilySearch:
        def __init__(self, **kwargs: Any) -> None:
            captured["constructor"] = kwargs

        def invoke(self, payload: dict[str, Any]) -> dict[str, list[Any]]:
            captured["payload"] = payload
            return {"results": []}

    monkeypatch.setenv("TAVILY_API_KEY", "test-key")
    monkeypatch.setattr(native, "TavilySearch", FakeTavilySearch)

    assert native.web_search.invoke({"query": "latest langchain"}) == {"results": []}
    assert captured["constructor"] == {
        "max_results": 5,
        "topic": "general",
        "search_depth": "basic",
    }
    assert captured["payload"] == {"query": "latest langchain"}
