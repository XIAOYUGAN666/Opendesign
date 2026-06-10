from __future__ import annotations

import asyncio
from types import SimpleNamespace

from langchain_core.tools import StructuredTool

from app.agent.prompting import PromptAssemblyContext, assemble_system_prompt
from app.agent.tools.mcp import McpToolProvider
from app.agent.tools.registry import describe_tool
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
        "app.agent.tools.mcp.load_tools_for_connectors",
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
