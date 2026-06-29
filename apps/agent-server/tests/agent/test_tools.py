import pytest

from app.agent.params.tools import create_native_tools
from app.settings import MissingSettingsError


def test_native_tools_include_web_search() -> None:
    tool_names = {tool.name for tool in create_native_tools()}

    assert "read_context_status" in tool_names
    assert "search_project_knowledge" in tool_names
    assert "web_search" in tool_names


def test_web_search_requires_tavily_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    tools = {tool.name: tool for tool in create_native_tools()}

    with pytest.raises(MissingSettingsError) as exc_info:
        tools["web_search"].invoke({"query": "latest structural engineering news"})

    assert exc_info.value.missing == ("TAVILY_API_KEY",)
