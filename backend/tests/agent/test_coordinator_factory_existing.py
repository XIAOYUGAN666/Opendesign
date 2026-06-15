from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace

from langchain_core.language_models.fake_chat_models import FakeListChatModel
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool

from app.agent.coordinator import build_opendesign_coordinator
from app.agent.coordinator.context import OpenDesignRunContext, context_from_submit
from app.agent.coordinator.hitl import RuntimeMcpToolPolicy
from app.agent.coordinator.middleware import RunScopedMcpToolsMiddleware
from app.agent.coordinator.modeling import configurable_model, resolve_model_name
from app.agent.coordinator.state import OpenDesignCoordinatorState
from app.agent.coordinator.subagents import build_subagents
from app.agent.coordinator.tools import (
    CapabilityScopedToolsMiddleware,
    filter_tools_for_run_context,
    group_tools_for_coordinator,
)


@tool
def tavily_search(query: str) -> str:
    """Search the web for current information."""

    return query


@tool
def search_dlubal_knowledge(query: str) -> str:
    """Search the local Dlubal knowledge base."""

    return query


@tool
def read_project_status() -> str:
    """Read project status."""

    return "ok"


@tool
def builtin_knowledge_lookup() -> str:
    """Read project knowledge."""

    return "knowledge"


@tool
def rfem_write_model() -> str:
    """Write the RFEM model."""

    return "written"


class BindableFakeChatModel(FakeListChatModel):
    def bind_tools(self, tools, **kwargs):  # noqa: ANN001 - LangChain test double signature.
        return self


def test_context_from_submit_uses_runtime_context_before_state() -> None:
    settings = SimpleNamespace(default_model="openai:gpt-5.4-mini")
    context = context_from_submit(
        {
            "user_id": "user-a",
            "project_id": "project-a",
            "model": "openai:gpt-5.4-mini",
            "web_search_enabled": True,
            "dlubal_knowledge_enabled": True,
            "enabled_mcp_servers": ["rfem"],
            "enabled_tool_groups": ["rfem.read"],
        },
        {"model_selection": {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}},
        settings,
    )

    assert context == OpenDesignRunContext(
        user_id="user-a",
        project_id="project-a",
        model="openai:gpt-5.4-mini",
        web_search_enabled=True,
        dlubal_knowledge_enabled=True,
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("rfem.read",),
        attachment_refs=(),
    )


def test_context_from_submit_ignores_state_model_selection() -> None:
    settings = SimpleNamespace(default_model="openai:gpt-5.4-mini")
    context = context_from_submit(
        {},
        {"model_selection": {"mode": "manual", "model_id": "deepseek:deepseek-v4-pro"}},
        settings,
    )

    assert context.model == "openai:gpt-5.4-mini"


def test_context_from_submit_parses_runtime_capability_flags() -> None:
    settings = SimpleNamespace(default_model="openai:gpt-5.4-mini")
    context = context_from_submit(
        {
            "web_search_enabled": "false",
            "dlubal_knowledge_enabled": "true",
        },
        {},
        settings,
    )

    assert context.web_search_enabled is False
    assert context.dlubal_knowledge_enabled is True


def test_resolve_model_name_rejects_empty_values() -> None:
    settings = SimpleNamespace(default_model="openai:gpt-5.4-mini")
    assert resolve_model_name("", settings) == "openai:gpt-5.4-mini"
    assert resolve_model_name(None, settings) == "openai:gpt-5.4-mini"
    assert resolve_model_name(" openai:gpt-5.4-mini ", settings) == "openai:gpt-5.4-mini"


def test_configurable_model_supports_async_streaming() -> None:
    assert "ConfigurableModelMiddleware" in type(configurable_model).__name__
    assert "awrap_model_call" in type(configurable_model).__dict__


def test_capability_scoped_tools_use_runtime_context() -> None:
    tools = [tavily_search, search_dlubal_knowledge, read_project_status]

    disabled = filter_tools_for_run_context(
        tools,
        OpenDesignRunContext(web_search_enabled=False, dlubal_knowledge_enabled=False),
    )
    assert [tool.name for tool in disabled] == ["read_project_status"]

    web_only = filter_tools_for_run_context(
        tools,
        OpenDesignRunContext(web_search_enabled=True, dlubal_knowledge_enabled=False),
    )
    assert [tool.name for tool in web_only] == ["tavily_search", "read_project_status"]

    all_enabled = filter_tools_for_run_context(
        tools,
        OpenDesignRunContext(web_search_enabled=True, dlubal_knowledge_enabled=True),
    )
    assert [tool.name for tool in all_enabled] == [
        "tavily_search",
        "search_dlubal_knowledge",
        "read_project_status",
    ]


def test_capability_scoped_tools_support_sync_and_async_hooks() -> None:
    middleware = CapabilityScopedToolsMiddleware()

    assert "wrap_model_call" in type(middleware).__dict__
    assert "awrap_model_call" in type(middleware).__dict__
    assert "wrap_tool_call" in type(middleware).__dict__
    assert "awrap_tool_call" in type(middleware).__dict__


def test_capability_scoped_tools_read_mapping_runtime_context() -> None:
    middleware = CapabilityScopedToolsMiddleware()
    request = SimpleNamespace(
        runtime=SimpleNamespace(
            context={
                "web_search_enabled": True,
                "dlubal_knowledge_enabled": False,
            }
        ),
        tools=[tavily_search, search_dlubal_knowledge, read_project_status],
    )
    request.override = lambda **updates: SimpleNamespace(
        runtime=request.runtime,
        tools=updates.get("tools", request.tools),
    )

    selected_names = middleware.wrap_model_call(
        request,
        lambda scoped_request: [tool.name for tool in scoped_request.tools],
    )

    assert selected_names == ["tavily_search", "read_project_status"]


def test_capability_scoped_tools_await_async_model_handler() -> None:
    middleware = CapabilityScopedToolsMiddleware()
    request = SimpleNamespace(
        runtime=SimpleNamespace(
            context=OpenDesignRunContext(
                web_search_enabled=True,
                dlubal_knowledge_enabled=False,
            )
        ),
        tools=[tavily_search, search_dlubal_knowledge, read_project_status],
    )
    request.override = lambda **updates: SimpleNamespace(
        runtime=request.runtime,
        tools=updates.get("tools", request.tools),
    )
    handler_awaited = False

    async def handler(scoped_request):  # noqa: ANN001 - lightweight request double.
        nonlocal handler_awaited
        await asyncio.sleep(0)
        handler_awaited = True
        return [tool.name for tool in scoped_request.tools]

    selected_names = asyncio.run(middleware.awrap_model_call(request, handler))

    assert handler_awaited is True
    assert selected_names == ["tavily_search", "read_project_status"]


def test_capability_scoped_tools_block_disabled_direct_tool_calls() -> None:
    middleware = CapabilityScopedToolsMiddleware()
    request = SimpleNamespace(
        runtime=SimpleNamespace(
            context=OpenDesignRunContext(dlubal_knowledge_enabled=False)
        ),
        tool=search_dlubal_knowledge,
        tool_call={"id": "call-disabled", "name": "search_dlubal_knowledge"},
    )
    sync_handler_called = False
    async_handler_called = False

    def sync_handler(_request):  # noqa: ANN001 - lightweight request double.
        nonlocal sync_handler_called
        sync_handler_called = True
        return "unexpected"

    async def async_handler(_request):  # noqa: ANN001 - lightweight request double.
        nonlocal async_handler_called
        await asyncio.sleep(0)
        async_handler_called = True
        return "unexpected"

    sync_result = middleware.wrap_tool_call(request, sync_handler)
    async_result = asyncio.run(middleware.awrap_tool_call(request, async_handler))

    assert isinstance(sync_result, ToolMessage)
    assert sync_result.status == "error"
    assert sync_result.tool_call_id == "call-disabled"
    assert isinstance(async_result, ToolMessage)
    assert async_result.status == "error"
    assert async_result.tool_call_id == "call-disabled"
    assert sync_handler_called is False
    assert async_handler_called is False


def test_deep_agent_state_extends_deep_agent_state() -> None:
    assert "__annotations__" in OpenDesignCoordinatorState.__dict__
    assert "pending_attachments" in OpenDesignCoordinatorState.__annotations__
    assert "mcp_snapshot" in OpenDesignCoordinatorState.__annotations__


def test_build_subagents_contains_required_open_design_agents() -> None:
    subagents = build_subagents(
        knowledge_tools=[],
        rfem_tools=[],
        attachment_tools=[],
    )
    names = {subagent["name"] for subagent in subagents}

    assert names == {
        "knowledge-researcher",
        "rfem-docs-researcher",
        "rfem-engineer",
        "attachment-analyst",
    }


def test_build_subagents_wires_capability_middleware_into_every_spec() -> None:
    subagents = build_subagents(
        knowledge_tools=[],
        rfem_tools=[],
        attachment_tools=[],
    )

    for subagent in subagents:
        assert any(
            isinstance(item, CapabilityScopedToolsMiddleware)
            for item in subagent.get("middleware", [])
        ), subagent["name"]


def test_build_subagents_wires_run_scoped_mcp_middleware_into_every_spec() -> None:
    runtime_policy = RuntimeMcpToolPolicy(
        known_tool_names=frozenset(
            {"mcp__rfem__health_check", "mcp__rfem__calculate_all"}
        ),
        read_only_tool_names=frozenset({"mcp__rfem__health_check"}),
        high_risk_tool_names=frozenset({"mcp__rfem__calculate_all"}),
    )
    subagents = build_subagents(
        knowledge_tools=[],
        rfem_tools=[],
        attachment_tools=[],
        runtime_mcp_policy=runtime_policy,
    )

    for subagent in subagents:
        assert any(
            isinstance(item, RunScopedMcpToolsMiddleware)
            for item in subagent.get("middleware", [])
        ), subagent["name"]


def test_build_subagents_assigns_explicit_runtime_mcp_allowlists() -> None:
    runtime_policy = RuntimeMcpToolPolicy(
        known_tool_names=frozenset(
            {"mcp__rfem__health_check", "mcp__rfem__calculate_all"}
        ),
        read_only_tool_names=frozenset({"mcp__rfem__health_check"}),
        high_risk_tool_names=frozenset({"mcp__rfem__calculate_all"}),
    )
    static_interrupt_policy = {
        "rfem_write_model": {"allowed_decisions": ["approve", "edit", "reject"]}
    }
    subagents = build_subagents(
        knowledge_tools=[],
        rfem_tools=[],
        attachment_tools=[],
        runtime_mcp_policy=runtime_policy,
        interrupt_on=static_interrupt_policy,
    )

    allowlists = {}
    interrupt_policies = {}
    for subagent in subagents:
        middleware = next(
            item
            for item in subagent["middleware"]
            if isinstance(item, RunScopedMcpToolsMiddleware)
        )
        allowlists[subagent["name"]] = middleware.allowed_tool_names
        interrupt_policies[subagent["name"]] = subagent.get("interrupt_on", {})

    assert allowlists == {
        "knowledge-researcher": frozenset(),
        "rfem-docs-researcher": frozenset({"mcp__rfem__health_check"}),
        "rfem-engineer": frozenset(
            {"mcp__rfem__health_check", "mcp__rfem__calculate_all"}
        ),
        "attachment-analyst": frozenset(),
    }
    assert interrupt_policies["rfem-engineer"] == {
        "rfem_write_model": {"allowed_decisions": ["approve", "edit", "reject"]},
        "mcp__rfem__calculate_all": {
            "allowed_decisions": ["approve", "edit", "reject"]
        },
    }
    assert interrupt_policies["rfem-docs-researcher"] == interrupt_policies["rfem-engineer"]


def test_group_tools_for_coordinator_excludes_static_mcp_tools_from_callable_lists() -> None:
    builtin_knowledge_lookup.metadata = {"tool_group": "knowledge", "risk_level": "read"}
    rfem_write_model.metadata = {
        "mcp_server": "rfem",
        "tool_group": "rfem.write",
        "risk_level": "high",
    }

    grouped = group_tools_for_coordinator([builtin_knowledge_lookup, rfem_write_model])

    assert [tool.name for tool in grouped.coordinator_tools] == []
    assert [tool.name for tool in grouped.knowledge_tools] == ["builtin_knowledge_lookup"]
    assert [tool.name for tool in grouped.rfem_tools] == []
    assert [tool.name for tool in grouped.attachment_tools] == []
    assert [tool.name for tool in grouped.high_risk_tools] == ["rfem_write_model"]


def test_build_opendesign_coordinator_returns_compiled_graph(tmp_path) -> None:
    settings = SimpleNamespace(
        default_model=BindableFakeChatModel(responses=["ok"]),
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "attachments",
        skills_dir=tmp_path / "skills",
    )
    agent = build_opendesign_coordinator(
        settings=settings,
        checkpointer=None,
        store=None,
        thread_id="thread-a",
        base_tools=[],
    )

    assert hasattr(agent, "invoke")
    assert hasattr(agent, "ainvoke")


def test_build_opendesign_coordinator_wires_capability_middleware(
    monkeypatch,
    tmp_path,
) -> None:
    captured: dict[str, object] = {}

    def fake_create_deep_agent(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(invoke=lambda *_args, **_kwargs: None)

    monkeypatch.setattr(
        "app.agent.coordinator.factory.create_deep_agent",
        fake_create_deep_agent,
    )
    settings = SimpleNamespace(
        default_model="openai:gpt-5.4-mini",
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "attachments",
        skills_dir=tmp_path / "skills",
    )

    build_opendesign_coordinator(
        settings=settings,
        checkpointer=None,
        store=None,
        thread_id="thread-a",
        base_tools=[],
    )

    middleware = captured["middleware"]
    assert any(isinstance(item, CapabilityScopedToolsMiddleware) for item in middleware)
    assert any(isinstance(item, RunScopedMcpToolsMiddleware) for item in middleware)


def test_build_opendesign_coordinator_merges_runtime_mcp_interrupt_policy(
    monkeypatch,
    tmp_path,
) -> None:
    captured: dict[str, object] = {}

    def fake_create_deep_agent(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(invoke=lambda *_args, **_kwargs: None)

    monkeypatch.setattr(
        "app.agent.coordinator.factory.create_deep_agent",
        fake_create_deep_agent,
    )
    settings = SimpleNamespace(
        default_model="openai:gpt-5.4-mini",
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "attachments",
        skills_dir=tmp_path / "skills",
    )

    build_opendesign_coordinator(
        settings=settings,
        checkpointer=None,
        store=None,
        thread_id="thread-a",
        base_tools=[],
    )

    interrupt_on = captured["interrupt_on"]
    assert "mcp__rfem__calculate_all" in interrupt_on

    root_mcp_middleware = next(
        item
        for item in captured["middleware"]
        if isinstance(item, RunScopedMcpToolsMiddleware)
    )
    assert root_mcp_middleware.allowed_tool_names == frozenset()
    rfem_engineer = next(
        subagent
        for subagent in captured["subagents"]
        if subagent["name"] == "rfem-engineer"
    )
    assert "mcp__rfem__calculate_all" in rfem_engineer["interrupt_on"]


def test_build_opendesign_coordinator_passes_static_high_risk_policy_to_subagents(
    monkeypatch,
    tmp_path,
) -> None:
    captured: dict[str, object] = {}

    def fake_create_deep_agent(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(invoke=lambda *_args, **_kwargs: None)

    monkeypatch.setattr(
        "app.agent.coordinator.factory.create_deep_agent",
        fake_create_deep_agent,
    )
    rfem_write_model.metadata = {
        "tool_group": "rfem.write",
        "risk_level": "high",
        "read_only": False,
    }
    settings = SimpleNamespace(
        default_model="openai:gpt-5.4-mini",
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "attachments",
        skills_dir=tmp_path / "skills",
    )

    build_opendesign_coordinator(
        settings=settings,
        checkpointer=None,
        store=None,
        thread_id="thread-a",
        base_tools=[rfem_write_model],
    )

    rfem_engineer = next(
        subagent
        for subagent in captured["subagents"]
        if subagent["name"] == "rfem-engineer"
    )
    assert "rfem_write_model" in rfem_engineer["interrupt_on"]
    assert "rfem_write_model" in captured["interrupt_on"]


def test_required_deep_agent_skills_exist() -> None:
    skills_dir = Path("backend/skills")
    required = {
        "rfem-modeling",
        "rfem-approval-safety",
        "knowledge-citation",
        "attachment-analysis",
        "engineering-reporting",
    }
    actual = {path.parent.name for path in skills_dir.glob("*/SKILL.md")}

    assert required.issubset(actual)
