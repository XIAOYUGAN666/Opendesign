from __future__ import annotations

import asyncio
from types import SimpleNamespace

import pytest
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool

from app.agent.coordinator.context import OpenDesignRunContext
from app.agent.coordinator.middleware import (
    McpToolBundle,
    RunScopedMcpToolsMiddleware,
    enabled_mcp_snapshot,
    filter_tools_for_context,
)


@tool
def read_rfem_model() -> str:
    """Read RFEM model."""
    return "model"


@tool
def write_rfem_model() -> str:
    """Write RFEM model."""
    return "written"


def make_fake_mcp_tool(name: str, metadata: dict[str, str]):
    @tool(name)
    def _inner() -> str:
        """Fake MCP tool."""
        return "ok"

    _inner.metadata = metadata
    return _inner


def test_enabled_mcp_snapshot_is_stable_and_serializable() -> None:
    context = OpenDesignRunContext(
        user_id="user-a",
        project_id="project-a",
        model="openai:gpt-5.4-mini",
        enabled_mcp_servers=("rfem", "knowledge"),
        enabled_tool_groups=("rfem.read",),
    )

    assert enabled_mcp_snapshot(context) == {
        "enabled_mcp_servers": ["rfem", "knowledge"],
        "enabled_tool_groups": ["rfem.read"],
    }


def test_filter_tools_for_context_keeps_allowed_groups() -> None:
    read_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.read"}
    write_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.write"}
    context = OpenDesignRunContext(
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("rfem.read",),
    )

    selected = filter_tools_for_context([read_rfem_model, write_rfem_model], context)

    assert [tool.name for tool in selected] == ["read_rfem_model"]


def test_filter_tools_for_context_keeps_allowed_canonical_tool_names() -> None:
    original_read_name = read_rfem_model.name
    original_read_metadata = getattr(read_rfem_model, "metadata", None)
    original_write_name = write_rfem_model.name
    original_write_metadata = getattr(write_rfem_model, "metadata", None)
    read_rfem_model.metadata = {
        "mcp_server": "rfem",
        "canonical_name": "mcp__rfem__health_check",
    }
    read_rfem_model.name = "mcp__rfem__health_check"
    write_rfem_model.metadata = {
        "mcp_server": "rfem",
        "canonical_name": "mcp__rfem__calculate_all",
    }
    write_rfem_model.name = "mcp__rfem__calculate_all"
    context = OpenDesignRunContext(
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("mcp__rfem__calculate_all",),
    )

    try:
        selected_names = [
            tool.name
            for tool in filter_tools_for_context([read_rfem_model, write_rfem_model], context)
        ]
    finally:
        read_rfem_model.name = original_read_name
        read_rfem_model.metadata = original_read_metadata
        write_rfem_model.name = original_write_name
        write_rfem_model.metadata = original_write_metadata

    assert selected_names == ["mcp__rfem__calculate_all"]


def test_filter_tools_for_context_returns_zero_tools_when_no_servers_enabled() -> None:
    read_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.read"}
    write_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.write"}

    selected = filter_tools_for_context(
        [read_rfem_model, write_rfem_model],
        OpenDesignRunContext(enabled_mcp_servers=(), enabled_tool_groups=()),
    )

    assert selected == []


def test_filter_tools_for_context_keeps_server_tools_when_group_filter_empty() -> None:
    read_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.read"}
    write_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.write"}

    selected = filter_tools_for_context(
        [read_rfem_model, write_rfem_model],
        OpenDesignRunContext(enabled_mcp_servers=("rfem",), enabled_tool_groups=()),
    )

    assert selected == [read_rfem_model, write_rfem_model]


def test_mcp_snapshot_defaults_missing_enabled_tool_groups_to_empty_list():
    context = {
        "enabled_mcp_servers": ["rfem"],
        "thread_id": "thread-a",
    }

    snapshot = enabled_mcp_snapshot(context)

    assert snapshot == {"enabled_mcp_servers": ["rfem"], "enabled_tool_groups": []}


def test_filter_tools_selects_server_tools_without_frontend_tool_groups():
    fake_tool = make_fake_mcp_tool(name="create_nodes", metadata={"mcp_server": "rfem"})

    selected = filter_tools_for_context([fake_tool], {"enabled_mcp_servers": ["rfem"]})

    assert selected == [fake_tool]


@pytest.mark.asyncio
async def test_mcp_tool_bundle_indexes_tools_by_name() -> None:
    bundle = McpToolBundle([read_rfem_model])
    assert bundle.tool_names == {"read_rfem_model"}
    assert bundle.tool_by_name("read_rfem_model") is read_rfem_model


def test_run_scoped_mcp_tools_before_agent_populates_snapshot_from_mapping_context() -> None:
    middleware = RunScopedMcpToolsMiddleware()

    updates = middleware.before_agent(
        {},
        SimpleNamespace(
            context={
                "enabled_mcp_servers": ["rfem"],
                "enabled_tool_groups": ["rfem.read"],
            }
        ),
    )

    assert updates == {
        "mcp_snapshot": {
            "enabled_mcp_servers": ["rfem"],
            "enabled_tool_groups": ["rfem.read"],
        }
    }


def test_run_scoped_mcp_tools_rejects_disabled_direct_mcp_tool_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    middleware = RunScopedMcpToolsMiddleware()
    read_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.read"}
    write_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.write"}

    async def fake_load_tools(_settings, connector_ids: list[str]):
        assert connector_ids == ["rfem"]
        return [read_rfem_model, write_rfem_model]

    monkeypatch.setattr(
        "app.agent.coordinator.middleware.load_tools_for_connectors",
        fake_load_tools,
    )

    request = SimpleNamespace(
        runtime=SimpleNamespace(
            context=OpenDesignRunContext(
                enabled_mcp_servers=("rfem",),
                enabled_tool_groups=("rfem.read",),
            )
        ),
        tool=write_rfem_model,
        tool_call={"id": "call-disabled", "name": "write_rfem_model"},
    )
    handler_called = False

    async def handler(_request):  # noqa: ANN001 - lightweight request double.
        nonlocal handler_called
        await asyncio.sleep(0)
        handler_called = True
        return "unexpected"

    result = asyncio.run(middleware.awrap_tool_call(request, handler))

    assert isinstance(result, ToolMessage)
    assert result.status == "error"
    assert result.tool_call_id == "call-disabled"
    assert handler_called is False


def test_run_scoped_mcp_tools_uses_bundle_tool_override_for_enabled_calls(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    middleware = RunScopedMcpToolsMiddleware(allowed_tool_names={"read_rfem_model"})
    read_rfem_model.metadata = {"mcp_server": "rfem", "tool_group": "rfem.read"}

    async def fake_load_tools(_settings, connector_ids: list[str]):
        assert connector_ids == ["rfem"]
        return [read_rfem_model]

    monkeypatch.setattr(
        "app.agent.coordinator.middleware.load_tools_for_connectors",
        fake_load_tools,
    )

    original_tool = SimpleNamespace(
        name="read_rfem_model",
        metadata={"mcp_server": "rfem", "tool_group": "rfem.read"},
    )
    request = SimpleNamespace(
        runtime=SimpleNamespace(
            context=OpenDesignRunContext(
                enabled_mcp_servers=("rfem",),
                enabled_tool_groups=("rfem.read",),
            )
        ),
        tool=original_tool,
        tool_call={"id": "call-enabled", "name": "read_rfem_model"},
    )
    request.override = lambda **updates: SimpleNamespace(
        runtime=request.runtime,
        tool=updates.get("tool", request.tool),
        tool_call=updates.get("tool_call", request.tool_call),
    )

    async def handler(scoped_request):  # noqa: ANN001 - lightweight request double.
        await asyncio.sleep(0)
        return scoped_request.tool

    result = asyncio.run(middleware.awrap_tool_call(request, handler))

    assert result is read_rfem_model


def test_run_scoped_mcp_tools_rejects_unknown_tools_after_graph_build(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    known_tool = read_rfem_model.model_copy(
        update={
            "name": "mcp__rfem__health_check",
            "metadata": {"mcp_server": "rfem", "risk_level": "read"},
        }
    )
    unknown_tool = write_rfem_model.model_copy(
        update={
            "name": "mcp__rfem__new_mutation",
            "metadata": {"mcp_server": "rfem", "risk_level": "high"},
        }
    )
    middleware = RunScopedMcpToolsMiddleware(allowed_tool_names={"mcp__rfem__health_check"})

    async def fake_load_tools(_settings, connector_ids: list[str]):
        assert connector_ids == ["rfem"]
        return [known_tool, unknown_tool]

    monkeypatch.setattr(
        "app.agent.coordinator.middleware.load_tools_for_connectors",
        fake_load_tools,
    )
    context = OpenDesignRunContext(
        enabled_mcp_servers=("rfem",),
        enabled_tool_groups=("mcp__rfem__health_check",),
    )
    model_request = SimpleNamespace(
        runtime=SimpleNamespace(context=context),
        tools=[],
    )
    model_request.override = lambda **updates: SimpleNamespace(
        runtime=model_request.runtime,
        tools=updates.get("tools", model_request.tools),
    )

    async def model_handler(scoped_request):  # noqa: ANN001 - request double.
        return [tool.name for tool in scoped_request.tools]

    visible_names = asyncio.run(middleware.awrap_model_call(model_request, model_handler))

    tool_request = SimpleNamespace(
        runtime=SimpleNamespace(context=context),
        tool=unknown_tool,
        tool_call={"id": "call-unknown", "name": "mcp__rfem__new_mutation"},
    )
    tool_handler_called = False

    async def tool_handler(_request):  # noqa: ANN001 - request double.
        nonlocal tool_handler_called
        tool_handler_called = True
        return "unexpected"

    result = asyncio.run(middleware.awrap_tool_call(tool_request, tool_handler))

    assert visible_names == ["mcp__rfem__health_check"]
    assert isinstance(result, ToolMessage)
    assert result.status == "error"
    assert result.tool_call_id == "call-unknown"
    assert tool_handler_called is False


def test_run_scoped_mcp_tools_sync_model_call_uses_bundle_tool_override(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    tool_instance = read_rfem_model.model_copy(
        update={
            "name": "mcp__rfem__health_check",
            "metadata": {
                "mcp_server": "rfem",
                "canonical_name": "mcp__rfem__health_check",
            },
        }
    )
    middleware = RunScopedMcpToolsMiddleware(allowed_tool_names={"mcp__rfem__health_check"})

    async def fake_load_tools(_settings, connector_ids: list[str]):
        assert connector_ids == ["rfem"]
        return [tool_instance]

    monkeypatch.setattr(
        "app.agent.coordinator.middleware.load_tools_for_connectors",
        fake_load_tools,
    )
    request = SimpleNamespace(
        runtime=SimpleNamespace(
            context=OpenDesignRunContext(
                enabled_mcp_servers=("rfem",),
                enabled_tool_groups=("mcp__rfem__health_check",),
            )
        ),
        tools=[],
    )
    request.override = lambda **updates: SimpleNamespace(
        runtime=request.runtime,
        tools=updates.get("tools", request.tools),
    )

    def handler(scoped_request):  # noqa: ANN001 - request double.
        return [tool.name for tool in scoped_request.tools]

    assert middleware.wrap_model_call(request, handler) == ["mcp__rfem__health_check"]


def test_run_scoped_mcp_tools_sync_tool_call_rejects_disabled_mcp_tool(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    unknown_tool = write_rfem_model.model_copy(
        update={
            "name": "mcp__rfem__unknown_write",
            "metadata": {"mcp_server": "rfem", "risk_level": "high"},
        }
    )
    middleware = RunScopedMcpToolsMiddleware(allowed_tool_names={"mcp__rfem__health_check"})

    async def fake_load_tools(_settings, connector_ids: list[str]):
        assert connector_ids == ["rfem"]
        return [unknown_tool]

    monkeypatch.setattr(
        "app.agent.coordinator.middleware.load_tools_for_connectors",
        fake_load_tools,
    )
    request = SimpleNamespace(
        runtime=SimpleNamespace(
            context=OpenDesignRunContext(
                enabled_mcp_servers=("rfem",),
                enabled_tool_groups=("mcp__rfem__unknown_write",),
            )
        ),
        tool=unknown_tool,
        tool_call={"id": "call-sync-unknown", "name": "mcp__rfem__unknown_write"},
    )
    handler_called = False

    def handler(_request):  # noqa: ANN001 - request double.
        nonlocal handler_called
        handler_called = True
        return "unexpected"

    result = middleware.wrap_tool_call(request, handler)

    assert isinstance(result, ToolMessage)
    assert result.status == "error"
    assert result.tool_call_id == "call-sync-unknown"
    assert handler_called is False
