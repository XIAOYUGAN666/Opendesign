from __future__ import annotations

from unittest.mock import MagicMock

import pytest

from app.agent.agent import make_agent
from app.agent.models import AgentRuntimeContext, DEFAULT_MODEL_ID


@pytest.mark.asyncio
async def test_make_agent_builds_deep_agent_with_native_models(monkeypatch: pytest.MonkeyPatch) -> None:
    call_order: list[str] = []
    settings = object()
    default_model = object()
    models = {DEFAULT_MODEL_ID: default_model}
    tools = [object()]
    registry = MagicMock()
    registry_path = object()
    registry.enabled_tools.return_value = [object()]
    interrupt_policy = {"dangerous.tool": {"allowed_decisions": ["approve", "reject"]}}
    router = object()
    tool_filtering = object()
    tool_observability = object()
    skills_backend = object()
    skills = ["/skills/"]
    graph = object()

    def fake_load_settings() -> object:
        call_order.append("load_settings")
        return settings

    def fake_create_model_catalog(received_settings: object) -> dict[str, object]:
        call_order.append("create_model_catalog")
        assert received_settings is settings
        return models

    async def fake_load_enabled_tools(
        received_registry: object,
        *,
        registry_path: object,
    ) -> list[object]:
        call_order.append("load_enabled_tools")
        assert received_registry is registry
        assert registry_path is expected_registry_path
        return tools

    create_deep_agent = MagicMock(return_value=graph)
    expected_registry_path = registry_path

    monkeypatch.setattr("app.agent.agent.load_settings", fake_load_settings)
    monkeypatch.setattr(
        "app.agent.agent.configure_observability",
        lambda received_settings: call_order.append("configure_observability"),
    )
    monkeypatch.setattr("app.agent.agent.create_model_catalog", fake_create_model_catalog)
    monkeypatch.setattr("app.agent.agent.default_registry_path", lambda: registry_path)
    monkeypatch.setattr(
        "app.agent.agent.read_tool_registry",
        lambda received_path: registry if received_path is registry_path else None,
    )
    monkeypatch.setattr("app.agent.agent.load_enabled_tools", fake_load_enabled_tools)
    monkeypatch.setattr("app.agent.agent.build_interrupt_policy", lambda tools: interrupt_policy)
    monkeypatch.setattr("app.agent.agent.create_model_router", lambda received_models, logger: router)
    monkeypatch.setattr(
        "app.agent.agent.create_tool_filtering",
        lambda received_registry_path, logger: tool_filtering,
    )
    monkeypatch.setattr("app.agent.agent.create_tool_observability", lambda logger: tool_observability)
    monkeypatch.setattr(
        "app.agent.agent.create_skills_backend",
        lambda: (skills_backend, skills),
    )
    monkeypatch.setattr("app.agent.agent.load_system_prompt", lambda: "system prompt")
    monkeypatch.setattr("app.agent.agent.create_deep_agent", create_deep_agent)

    result = await make_agent({})

    assert result is graph
    assert call_order[:3] == ["load_settings", "configure_observability", "create_model_catalog"]
    assert call_order.index("load_settings") < call_order.index("load_enabled_tools")
    create_deep_agent.assert_called_once_with(
        model=models[DEFAULT_MODEL_ID],
        tools=tools,
        system_prompt="system prompt",
        middleware=[router, tool_filtering, tool_observability],
        backend=skills_backend,
        skills=skills,
        context_schema=AgentRuntimeContext,
        interrupt_on=interrupt_policy,
    )
