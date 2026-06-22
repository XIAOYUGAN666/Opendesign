from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from langchain.agents.middleware import ModelRequest
from langchain.agents.middleware.types import ToolCallRequest

from app.agent.tool_filtering import ToolRegistryFilteringMiddleware


def write_registry(path: Path, *, web_search_enabled: bool) -> None:
    path.write_text(
        json.dumps(
            {
                "revision": 1,
                "updatedAt": "2026-06-22T00:00:00Z",
                "providers": [
                    {
                        "id": "opendesign-agent-native",
                        "kind": "native",
                        "status": "running",
                    },
                    {
                        "id": "dlubal-rfem-mcp_server",
                        "kind": "mcp",
                        "status": "running",
                        "endpoint": "http://127.0.0.1:8765/mcp",
                    },
                ],
                "tools": [
                    {
                        "provider": "opendesign-agent-native",
                        "name": "web_search",
                        "kind": "native",
                        "risk": "external_effect",
                        "enabled": web_search_enabled,
                        "interrupt": {"required": False},
                    },
                    {
                        "provider": "dlubal-rfem-mcp_server",
                        "name": "dlubal_rfem_get_active_model_info",
                        "kind": "mcp",
                        "risk": "read",
                        "enabled": True,
                        "interrupt": {"required": False},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )


def test_wrap_model_call_filters_disabled_tools(tmp_path: Path) -> None:
    registry_path = tmp_path / "current.json"
    write_registry(registry_path, web_search_enabled=False)
    middleware = ToolRegistryFilteringMiddleware(registry_path)
    web_search = SimpleNamespace(name="web_search")
    rfem_read = SimpleNamespace(name="dlubal_rfem_get_active_model_info")
    request = ModelRequest(model=object(), messages=[], tools=[web_search, rfem_read])

    captured = {}

    def handler(next_request: ModelRequest):
        captured["tools"] = next_request.tools
        return "ok"

    assert middleware.wrap_model_call(request, handler) == "ok"
    assert captured["tools"] == [rfem_read]


@pytest.mark.asyncio
async def test_wrap_tool_call_rejects_disabled_tool(tmp_path: Path) -> None:
    registry_path = tmp_path / "current.json"
    write_registry(registry_path, web_search_enabled=False)
    middleware = ToolRegistryFilteringMiddleware(registry_path)
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "web_search", "args": {}},
        tool=None,
        state={},
        runtime=None,
    )

    async def handler(next_request: ToolCallRequest):
        raise AssertionError("disabled tool must not execute")

    result = await middleware.awrap_tool_call(request, handler)

    assert result.status == "error"
    assert result.tool_call_id == "call_1"
    assert result.content == "Tool web_search is disabled by OpenDesign Tool Registry."
