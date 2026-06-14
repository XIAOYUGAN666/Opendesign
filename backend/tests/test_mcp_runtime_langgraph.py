from __future__ import annotations

import asyncio
import os
from types import SimpleNamespace

from blockbuster import blockbuster_ctx
from langchain_core.tools import StructuredTool

from app.agent.prompting import PromptAssemblyContext, assemble_system_prompt
from app.capabilities.catalog import describe_tool
from app.capabilities.factory import build_capability_catalog
from app.capabilities.mcp import (
    McpToolProvider,
    build_mcp_control_tools,
)
from app.mcp_runtime.tools import build_mcp_runtime_status_tools


def _tool(name: str):
    tool = StructuredTool.from_function(
        func=lambda value="": value,
        name=name,
        description=f"{name} description",
    )
    tool.metadata = {"connector_id": "rfem", "mcp_tool_name": name}
    return tool


def test_status_tools_are_read_only_and_default_enabled():
    tools = build_mcp_runtime_status_tools(SimpleNamespace(list_connectors=lambda: []))
    descriptors = [describe_tool(tool) for tool in tools]

    assert [tool.name for tool in tools] == [
        "mcp_list_connectors",
        "mcp_get_connector_status",
        "mcp_get_thread_settings",
    ]
    assert all(descriptor.read_only for descriptor in descriptors)
    assert all(descriptor.enabled_by_default for descriptor in descriptors)


def test_mcp_tool_provider_filters_new_snapshot_shape(monkeypatch):
    async def fake_load_tools_for_connectors(settings, connector_ids):
        return [_tool("mcp__rfem__health_check"), _tool("mcp__rfem__create_nodes")]

    monkeypatch.setattr(
        "app.capabilities.mcp.load_tools_for_connectors",
        fake_load_tools_for_connectors,
        raising=False,
    )
    provider = McpToolProvider(SimpleNamespace())

    tools = asyncio.run(
        provider.tools_for_state(
            {
                "mcp": {
                    "catalog_revision": "rev",
                    "enabled_connectors": ["rfem"],
                    "enabled_tools": ["mcp__rfem__health_check"],
                }
            }
        )
    )

    assert [tool.name for tool in tools] == ["mcp__rfem__health_check"]


def test_mcp_control_tools_do_not_register_legacy_protocol_helpers():
    tools = build_mcp_control_tools(SimpleNamespace(mcp_servers={}))
    names = [tool.name for tool in tools]

    assert "mcp_connect" in names
    assert "mcp_list_servers" in names
    assert "mcp_call_tool" not in names
    assert "mcp_get_tool_description" not in names


def test_mcp_descriptor_marks_high_risk_tools_for_confirmation():
    tool = _tool("mcp__rfem__create_nodes")
    tool.metadata = {
        "connector_id": "rfem",
        "mcp_tool_name": "create_nodes",
        "risk_level": "high",
        "requires_confirmation": True,
        "profile": "model_editing",
    }

    descriptor = describe_tool(tool)

    assert descriptor.source == "mcp"
    assert descriptor.group == "rfem"
    assert descriptor.risk_level == "high"
    assert descriptor.requires_confirmation is True


def test_mcp_skill_injection_enters_system_prompt():
    result = assemble_system_prompt(
        PromptAssemblyContext(
            state={
                "mcp": {
                    "skill_injections": [
                        {"name": "dlubal-rfem", "level": "medium"},
                    ],
                },
            },
        )
    )

    content = "\n".join(str(message.content) for message in result.messages)
    assert "mcp_skill_injections" in result.section_names
    assert "dlubal-rfem" in content
    assert "medium" in content


def test_mcp_prompt_lists_canonical_tools_without_legacy_protocol_names():
    result = assemble_system_prompt(
        PromptAssemblyContext(
            state={"mcp": {"enabled_connectors": ["rfem"]}},
            enabled_tool_names=[
                "mcp_get_thread_settings",
                "mcp__rfem__create_nodes",
            ],
        )
    )

    content = "\n".join(str(message.content) for message in result.messages)
    assert "mcp__rfem__create_nodes" in content
    assert "直接调用" in content
    assert "mcp_call_tool" not in content
    assert "mcp_get_tool_description" not in content


def test_mcp_tool_provider_discovers_tools_without_blocking_event_loop(monkeypatch, tmp_path):
    async def fake_load_tools_for_connectors(settings, connector_ids):
        os.getcwd()
        return [_tool("mcp__rfem__health_check")]

    monkeypatch.setattr(
        "app.capabilities.mcp.load_tools_for_connectors",
        fake_load_tools_for_connectors,
        raising=False,
    )
    provider = McpToolProvider(
        SimpleNamespace(mcp_config_path=tmp_path / "missing-mcp.json", mcp_servers={})
    )

    async def discover_tools():
        return await provider.tools_for_state(
            {
                "mcp": {
                    "catalog_revision": "rev",
                    "enabled_connectors": ["rfem"],
                    "enabled_tools": ["mcp__rfem__health_check"],
                }
            }
        )

    with blockbuster_ctx():
        tools = asyncio.run(discover_tools())

    assert [tool.name for tool in tools] == ["mcp__rfem__health_check"]


def test_runtime_tool_registry_initializes_mcp_service_without_blocking(
    monkeypatch,
    tmp_path,
):
    import app.capabilities.factory as capability_factory
    from app.mcp_runtime.service import mcp_runtime_service

    async def fake_load_mcp_tools(settings):
        return []

    mcp_runtime_service.cache_clear()
    monkeypatch.setattr(capability_factory, "load_mcp_tools", fake_load_mcp_tools)
    monkeypatch.setattr(capability_factory, "build_web_search_tools", lambda: [])
    monkeypatch.setattr(
        capability_factory,
        "build_dlubal_knowledge_tool",
        lambda settings: _tool("search_dlubal_knowledge"),
    )
    monkeypatch.setattr(capability_factory, "AttachmentStore", lambda *args, **kwargs: object())
    monkeypatch.setattr(capability_factory, "build_attachment_tools", lambda **kwargs: [])
    settings = SimpleNamespace(
        mcp_servers={},
        attachment_db_path=tmp_path / "attachments.sqlite",
        attachment_storage_root=tmp_path / "attachments",
        skills_dir=tmp_path / "skills",
    )

    async def build_registry():
        with blockbuster_ctx():
            return await build_capability_catalog(settings)

    registry = asyncio.run(build_registry())
    names = [tool.name for tool in registry.tools]

    assert "mcp_get_thread_settings" in names
