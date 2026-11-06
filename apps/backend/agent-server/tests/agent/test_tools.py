from uuid import uuid4

from app.agent.params.tools import create_tools_param
from app.agent.params.middleware.runtime import select_runtime_tools
from app.agent.run_context import EffectiveRunContext


def test_web_tools_are_registered_independently_of_key(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_SEARCH_API_KEY", raising=False)
    assert {tool.name for tool in create_tools_param()} == {"web_search", "web_fetch"}


def test_frozen_intent_selects_web_tools():
    effective = EffectiveRunContext(
        thread_id=uuid4(), logical_run_id=uuid4(), workspace_id=uuid4(),
        workspace_binding_version=1, permission_profile="full_access",
        permission_profile_revision=1, reviewer_route="none", web_access_enabled=True,
    )
    assert {tool.name for tool in select_runtime_tools(create_tools_param(), effective)} == {"web_search", "web_fetch"}
    assert select_runtime_tools(create_tools_param(), None) == []
