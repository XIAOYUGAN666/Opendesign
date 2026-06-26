from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from app.agent.agent import make_agent
from app.agent.models import AgentRuntimeContext, DEFAULT_MODEL_ID
from app.agent.tool_loader import LoadedToolInventory
from app.agent.tools.inventory import ToolInventory


@pytest.mark.asyncio
async def test_make_agent_builds_deep_agent_with_native_models(monkeypatch: pytest.MonkeyPatch) -> None:
    call_order: list[str] = []
    settings = object()
    default_model = object()
    models = {DEFAULT_MODEL_ID: default_model}
    tools = [object()]
    inventory = ToolInventory(items=[])
    loaded_tools = LoadedToolInventory(tools=tools, inventory=inventory)
    capability_registry = object()
    runtime_state = object()
    router = object()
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
        received_capabilities: object,
        received_runtime: object,
        *,
        session_manager: object,
    ) -> LoadedToolInventory:
        call_order.append("load_tool_inventory")
        assert received_capabilities is capability_registry
        assert received_runtime is runtime_state
        assert session_manager is not None
        return loaded_tools

    create_governed_deep_agent = MagicMock(return_value=deep_agent)
    create_governance_graph = MagicMock(return_value=governance_graph)

    monkeypatch.setattr("app.agent.agent.load_settings", fake_load_settings)
    monkeypatch.setattr(
        "app.agent.agent.configure_observability",
        lambda received_settings: call_order.append("configure_observability"),
    )
    monkeypatch.setattr("app.agent.agent.create_model_catalog", fake_create_model_catalog)
    monkeypatch.setattr("app.agent.agent.read_capability_registry", lambda: capability_registry)
    monkeypatch.setattr(
        "app.agent.agent.merge_builtin_capabilities",
        lambda received_registry: received_registry,
    )
    monkeypatch.setattr("app.agent.agent.read_tool_runtime_state", lambda: runtime_state)
    monkeypatch.setattr("app.agent.agent.load_tool_inventory", fake_load_tool_inventory)
    monkeypatch.setattr("app.agent.agent.create_model_router", lambda received_models, logger: router)
    monkeypatch.setattr("app.agent.agent.create_tool_observability", lambda logger: tool_observability)
    monkeypatch.setattr(
        "app.agent.agent.create_skills_backend",
        lambda: (skills_backend, skills),
    )
    monkeypatch.setattr("app.agent.agent.load_system_prompt", lambda: "system prompt")
    monkeypatch.setattr(
        "app.agent.agent.create_governed_deep_agent",
        create_governed_deep_agent,
    )
    monkeypatch.setattr("app.agent.agent.create_governance_graph", create_governance_graph)

    result = await make_agent({})

    assert result is governance_graph
    assert call_order[:3] == ["load_settings", "configure_observability", "create_model_catalog"]
    assert call_order.index("load_settings") < call_order.index("load_tool_inventory")
    create_governed_deep_agent.assert_called_once()
    contract = create_governed_deep_agent.call_args.args[0]
    assert contract.model is models[DEFAULT_MODEL_ID]
    assert contract.visible_tools == tools
    assert contract.all_tools == tools
    assert contract.system_prompt == "system prompt"
    assert contract.backend is skills_backend
    assert contract.skills == skills
    assert contract.context_schema is AgentRuntimeContext
    assert contract.router is router
    assert contract.observability is tool_observability
    assert contract.dynamic_capability_tools is None
    create_governance_graph.assert_called_once_with(
        deep_agent=deep_agent,
        default_capability_registry=capability_registry,
        default_tool_runtime_state=runtime_state,
        default_inventory=inventory,
    )


@pytest.mark.asyncio
async def test_make_agent_loads_skills_backend_off_event_loop(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = object()
    default_model = object()
    models = {DEFAULT_MODEL_ID: default_model}
    inventory = ToolInventory(items=[])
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
    monkeypatch.setattr("app.agent.agent.read_capability_registry", lambda: object())
    monkeypatch.setattr(
        "app.agent.agent.merge_builtin_capabilities",
        lambda received_registry: received_registry,
    )
    monkeypatch.setattr("app.agent.agent.read_tool_runtime_state", lambda: object())
    monkeypatch.setattr(
        "app.agent.agent.load_tool_inventory",
        AsyncMock(return_value=LoadedToolInventory(tools=[], inventory=inventory)),
    )
    monkeypatch.setattr("app.agent.agent.create_model_router", lambda received_models, logger: object())
    monkeypatch.setattr("app.agent.agent.create_tool_observability", lambda logger: object())
    monkeypatch.setattr("app.agent.agent.create_skills_backend", fake_create_skills_backend)
    monkeypatch.setattr("app.agent.agent.load_system_prompt", lambda: "system prompt")
    monkeypatch.setattr(
        "app.agent.agent.create_governed_deep_agent",
        MagicMock(return_value=object()),
    )
    monkeypatch.setattr("app.agent.agent.create_governance_graph", MagicMock(return_value=object()))

    await make_agent({})

    assert ran_on_event_loop is False
