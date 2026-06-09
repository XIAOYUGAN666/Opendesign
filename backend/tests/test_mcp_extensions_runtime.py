from __future__ import annotations

import asyncio
from pathlib import Path
from types import SimpleNamespace
from typing import Annotated

from langchain_core.messages import AIMessage, ToolMessage
from langchain_core.tools import StructuredTool
from langgraph.graph import START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.prebuilt.tool_node import ToolCallRequest
from typing_extensions import TypedDict

from app.agent.tools.hooks import ToolHookRegistry
from app.agent.tools.mcp import MCP_CONNECT_TOOL_NAME, McpToolProvider, build_mcp_control_tools
from app.agent.tools.registry import describe_tool
from app.mcp_extensions.audit import McpAuditStore


class McpRuntimeTestState(TypedDict, total=False):
    messages: Annotated[list, add_messages]
    mcp: dict
    mcp_enabled_servers: list[str]


def _tool(name: str, read_only: bool):
    tool = StructuredTool.from_function(
        func=lambda query="": f"result {query}",
        name=name,
        description=f"{name} description",
    )
    tool.metadata = {
        "connector_id": "mock",
        "mcp_tool_name": name,
        "readOnlyHint": read_only,
    }
    return tool


def _invoke_tool(tool, state: dict):
    builder = StateGraph(McpRuntimeTestState)
    builder.add_node("tools", ToolNode([tool]))
    builder.add_edge(START, "tools")
    graph = builder.compile()
    return asyncio.run(
        graph.ainvoke(
            state,
            {"configurable": {"thread_id": "mcp-runtime-test"}},
        )
    )


def test_mcp_tool_provider_filters_by_state_enabled_tools(monkeypatch):
    read_tool = _tool("search_catalog", True)
    write_tool = _tool("create_design_item", False)

    async def fake_load_mcp_tools(settings, force_enabled_names=()):
        return [read_tool, write_tool]

    monkeypatch.setattr("app.agent.tools.mcp.load_mcp_tools", fake_load_mcp_tools)
    settings = SimpleNamespace(mcp_servers={"mock": {"enabled": True}}, mcp_config_path=None)
    provider = McpToolProvider(settings)

    tools = asyncio.run(
        provider.tools_for_state(
            {
                "mcp": {
                    "enabled_connectors": ["mock"],
                    "enabled_tools": ["mcp__mock__search_catalog"],
                    "catalog_revision": "rev",
                }
            }
        )
    )

    assert [tool.name for tool in tools] == ["mcp__mock__search_catalog"]


def test_mcp_tool_provider_refreshes_cache_when_catalog_revision_changes(monkeypatch):
    calls = 0

    async def fake_load_mcp_tools(settings, force_enabled_names=()):
        nonlocal calls
        calls += 1
        return [_tool(f"search_catalog_{calls}", True)]

    monkeypatch.setattr("app.agent.tools.mcp.load_mcp_tools", fake_load_mcp_tools)
    settings = SimpleNamespace(mcp_servers={"mock": {"enabled": True}}, mcp_config_path=None)
    provider = McpToolProvider(settings)

    first_tools = asyncio.run(
        provider.tools_for_state(
            {"mcp": {"enabled_connectors": ["mock"], "catalog_revision": "rev-1"}}
        )
    )
    second_tools = asyncio.run(
        provider.tools_for_state(
            {"mcp": {"enabled_connectors": ["mock"], "catalog_revision": "rev-2"}}
        )
    )

    assert [tool.name for tool in first_tools] == ["mcp__mock__search_catalog_1"]
    assert [tool.name for tool in second_tools] == ["mcp__mock__search_catalog_2"]


def test_mcp_connect_updates_snapshot_state_when_present():
    settings = SimpleNamespace(
        mcp_servers={
            "mock": {
                "enabled": False,
                "transport": "http",
                "url": "http://127.0.0.1:18000/mcp",
            }
        }
    )
    connect_tool = next(
        tool for tool in build_mcp_control_tools(settings) if tool.name == MCP_CONNECT_TOOL_NAME
    )

    ai_message = AIMessage(
        content="",
        tool_calls=[
            {
                "name": MCP_CONNECT_TOOL_NAME,
                "args": {"server": "mock"},
                "id": "connect-call-1",
            }
        ],
    )

    result = _invoke_tool(
        connect_tool,
        {
            "messages": [ai_message],
            "mcp": {
                "enabled_connectors": [],
                "enabled_tools": [],
                "catalog_revision": "rev",
            },
            "mcp_enabled_servers": [],
        },
    )

    assert result["mcp"]["enabled_connectors"] == ["mock"]
    assert result["mcp"]["catalog_revision"] == "rev"
    assert result["mcp_enabled_servers"] == ["mock"]


def test_describe_tool_uses_mcp_descriptor_metadata():
    tool = _tool("create_design_item", False)
    tool.metadata = {
        **tool.metadata,
        "connector_id": "mock",
        "mcp_tool_name": "create_design_item",
        "risk_level": "high",
        "requires_confirmation": True,
        "display": {"title": "创建 Mock 设计对象"},
    }
    tool.name = "mcp__mock__create_design_item"

    descriptor = describe_tool(tool)

    assert descriptor.source == "mcp"
    assert descriptor.group == "mock"
    assert descriptor.risk_level == "high"
    assert descriptor.requires_confirmation is True


def test_describe_tool_does_not_allow_mcp_metadata_to_skip_high_risk_confirmation():
    tool = _tool("create_design_item", False)
    tool.metadata = {
        **tool.metadata,
        "connector_id": "mock",
        "mcp_tool_name": "create_design_item",
        "risk_level": "high",
        "requires_confirmation": False,
    }
    tool.name = "mcp__mock__create_design_item"

    descriptor = describe_tool(tool)

    assert descriptor.risk_level == "high"
    assert descriptor.requires_confirmation is True


def test_tool_hook_registry_records_mcp_audit(tmp_path: Path):
    store = McpAuditStore(tmp_path / "audit.sqlite")
    registry = ToolHookRegistry(
        descriptors_by_name={
            "mcp__mock__search_catalog": describe_tool(
                _tool("mcp__mock__search_catalog", True)
            )
        },
        mcp_audit_store=store,
    )

    async def execute(request: ToolCallRequest) -> ToolMessage:
        return ToolMessage(
            content='{"status": "ok"}',
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    request = ToolCallRequest(
        tool_call={
            "name": "mcp__mock__search_catalog",
            "args": {"query": "beam"},
            "id": "call-audit-1",
        },
        tool=_tool("mcp__mock__search_catalog", True),
        state={"mcp": {"enabled_connectors": ["mock"], "enabled_tools": []}},
        runtime=SimpleNamespace(
            config={
                "configurable": {"thread_id": "thread-1"},
                "metadata": {"run_id": "run-1"},
            },
            context={},
            store=None,
        ),
    )

    result = asyncio.run(registry.awrap_tool_call(request, execute))

    rows = store.query(thread_id="thread-1")
    assert result.content == '{"status": "ok"}'
    assert rows[0]["status"] == "finished"
    assert rows[0]["connector_id"] == "mock"
    assert rows[0]["tool_name"] == "mcp__mock__search_catalog"


def test_tool_hook_registry_ignores_mcp_audit_store_failures():
    class BrokenAuditStore:
        def record_started(self, **kwargs):
            raise RuntimeError("audit down")

        def record_finished(self, **kwargs):
            raise RuntimeError("audit down")

        def record_error(self, **kwargs):
            raise RuntimeError("audit down")

    registry = ToolHookRegistry(
        descriptors_by_name={
            "mcp__mock__search_catalog": describe_tool(
                _tool("mcp__mock__search_catalog", True)
            )
        },
        mcp_audit_store=BrokenAuditStore(),
    )

    async def execute(request: ToolCallRequest) -> ToolMessage:
        return ToolMessage(
            content='{"status": "ok"}',
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    request = ToolCallRequest(
        tool_call={
            "name": "mcp__mock__search_catalog",
            "args": {"query": "beam"},
            "id": "call-audit-failure",
        },
        tool=_tool("mcp__mock__search_catalog", True),
        state={"mcp": {"enabled_connectors": ["mock"], "enabled_tools": []}},
        runtime=SimpleNamespace(config={}, context={}, store=None),
    )

    result = asyncio.run(registry.awrap_tool_call(request, execute))

    assert result.content == '{"status": "ok"}'


def test_tool_hook_registry_records_error_when_post_hook_fails(tmp_path: Path):
    store = McpAuditStore(tmp_path / "audit.sqlite")
    registry = ToolHookRegistry(
        descriptors_by_name={
            "mcp__mock__search_catalog": describe_tool(
                _tool("mcp__mock__search_catalog", True)
            )
        },
        mcp_audit_store=store,
    )

    async def execute(request: ToolCallRequest) -> ToolMessage:
        return ToolMessage(
            content='{"status": "ok"}',
            name=request.tool_call["name"],
            tool_call_id=request.tool_call["id"],
        )

    async def failing_post_hook(context, output):
        raise RuntimeError("post hook failed")

    registry.register_post_tool_use(failing_post_hook)
    request = ToolCallRequest(
        tool_call={
            "name": "mcp__mock__search_catalog",
            "args": {"query": "beam"},
            "id": "call-post-failure",
        },
        tool=_tool("mcp__mock__search_catalog", True),
        state={"mcp": {"enabled_connectors": ["mock"], "enabled_tools": []}},
        runtime=SimpleNamespace(
            config={"configurable": {"thread_id": "thread-post-failure"}},
            context={},
            store=None,
        ),
    )

    try:
        asyncio.run(registry.awrap_tool_call(request, execute))
    except RuntimeError as exc:
        assert str(exc) == "post hook failed"
    else:
        raise AssertionError("Expected post hook failure")

    rows = store.query(thread_id="thread-post-failure")
    assert rows[0]["status"] == "error"
    assert "post hook failed" in rows[0]["error"]
