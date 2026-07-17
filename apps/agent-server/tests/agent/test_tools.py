import pytest

from app.agent.params.tools import create_native_tools
from app.settings import MissingSettingsError


def test_native_tools_include_web_search_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")

    tool_names = {tool.name for tool in create_native_tools()}

    assert tool_names == {"web_search"}


def test_web_search_requires_tavily_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    tools = {tool.name: tool for tool in create_native_tools()}

    assert tools == {}
