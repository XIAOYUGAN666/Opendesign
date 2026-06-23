from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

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
    registered_tool_snapshots = [object()]
    registry.tools = registered_tool_snapshots
    registry_path = object()
    interrupt_policy = {"dangerous.tool": {"allowed_decisions": ["approve", "reject"]}}
    router = object()
    tool_filtering = object()
    tool_observability = object()
    skills_backend = object()
    skills = ["/skills/"]
    deep_agent = object()
    governance_graph = object()

    def fake_load_settings() -> object:
        call_order.append("load_settings")
        return settings

    def fake_create_model_catalog(received_settings: object) -> dict[str, object]:
        call_order.append("create_model_catalog")
        assert received_settings is settings
        return models

    async def fake_load_tool_inventory(
        received_registry: object,
        *,
        registry_path: object,
    ) -> list[object]:
        call_order.append("load_tool_inventory")
        assert received_registry is registry
        assert registry_path is expected_registry_path
        return tools

    create_deep_agent = MagicMock(return_value=deep_agent)
    create_governance_graph = MagicMock(return_value=governance_graph)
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
    monkeypatch.setattr("app.agent.agent.load_tool_inventory", fake_load_tool_inventory)
    def fake_build_interrupt_policy(received_tools: list[object]):
        assert received_tools is registered_tool_snapshots
        return interrupt_policy

    monkeypatch.setattr("app.agent.agent.build_interrupt_policy", fake_build_interrupt_policy)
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
    monkeypatch.setattr("app.agent.agent.create_governance_graph", create_governance_graph)

    result = await make_agent({})

    assert result is governance_graph
    assert call_order[:3] == ["load_settings", "configure_observability", "create_model_catalog"]
    assert call_order.index("load_settings") < call_order.index("load_tool_inventory")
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
    create_governance_graph.assert_called_once_with(deep_agent=deep_agent)


@pytest.mark.asyncio
async def test_make_agent_loads_skills_backend_off_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = object()
    default_model = object()
    models = {DEFAULT_MODEL_ID: default_model}
    registry = MagicMock()
    registry.tools = []
    registry_path = object()
    skills_backend = object()
    skills = ["/skills/"]
    ran_on_event_loop: bool | None = None

    def fake_create_skills_backend() -> tuple[object, list[str]]:
        nonlocal ran_on_event_loop
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            ran_on_event_loop = False
        else:
            ran_on_event_loop = True
        return skills_backend, skills

    monkeypatch.setattr("app.agent.agent.load_settings", lambda: settings)
    monkeypatch.setattr("app.agent.agent.configure_observability", lambda received_settings: None)
    monkeypatch.setattr("app.agent.agent.create_model_catalog", lambda received_settings: models)
    monkeypatch.setattr("app.agent.agent.default_registry_path", lambda: registry_path)
    monkeypatch.setattr("app.agent.agent.read_tool_registry", lambda received_path: registry)
    monkeypatch.setattr("app.agent.agent.load_tool_inventory", AsyncMock(return_value=[]))
    monkeypatch.setattr("app.agent.agent.build_interrupt_policy", lambda tools: {})
    monkeypatch.setattr("app.agent.agent.create_model_router", lambda received_models, logger: object())
    monkeypatch.setattr("app.agent.agent.create_tool_filtering", lambda received_path, logger: object())
    monkeypatch.setattr("app.agent.agent.create_tool_observability", lambda logger: object())
    monkeypatch.setattr("app.agent.agent.create_skills_backend", fake_create_skills_backend)
    monkeypatch.setattr("app.agent.agent.load_system_prompt", lambda: "system prompt")
    monkeypatch.setattr("app.agent.agent.create_deep_agent", MagicMock(return_value=object()))
    monkeypatch.setattr("app.agent.agent.create_governance_graph", MagicMock(return_value=object()))

    await make_agent({})

    assert ran_on_event_loop is False
