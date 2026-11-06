import pytest

from app.agent.params.tools import create_native_tools


def test_native_tools_include_web_search_when_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TAVILY_API_KEY", "test-key")

    tool_names = {tool.name for tool in create_native_tools()}

    assert tool_names == {"web_search"}


def test_web_search_requires_tavily_api_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("TAVILY_API_KEY", raising=False)
    tools = {tool.name: tool for tool in create_native_tools()}

    assert tools == {}


def test_new_web_intent_never_assembles_legacy_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    from uuid import uuid4
    from app.agent.params.tools.factory import create_tools_param
    from app.agent.params.middleware.runtime import select_runtime_tools
    from app.agent.run_context import EffectiveRunContext

    monkeypatch.setenv("TAVILY_API_KEY", "synthetic-legacy-key")
    effective = EffectiveRunContext(
        thread_id=uuid4(), logical_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, permission_profile="full_access",
        permission_profile_revision=1, reviewer_route="none", web_access_enabled=True,
    )
    assert select_runtime_tools(create_tools_param(), effective) == []
