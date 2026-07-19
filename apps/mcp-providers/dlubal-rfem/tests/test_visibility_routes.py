from __future__ import annotations

import httpx
import pytest
from fastmcp import Client

from dlubal_rfem_mcp.server import create_app


def asgi_client(app):
    return httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app.http_app(path="/mcp")),
        base_url="http://test",
    )


@pytest.mark.asyncio
async def test_visibility_route_is_503_when_control_token_unconfigured(monkeypatch) -> None:
    monkeypatch.delenv("OPENDESIGN_MCP_CONTROL_TOKEN", raising=False)
    app = create_app()

    async with asgi_client(app) as client:
        response = await client.get("/opendesign/visibility/tools")

    assert response.status_code == 503
    assert "tools" not in response.json()


@pytest.mark.asyncio
@pytest.mark.parametrize("authorization", [None, "Bearer wrong", "Basic token"])
async def test_visibility_route_rejects_missing_or_wrong_token(
    monkeypatch,
    authorization: str | None,
) -> None:
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", "correct-token")
    app = create_app()
    headers = {} if authorization is None else {"Authorization": authorization}

    async with asgi_client(app) as client:
        response = await client.get(
            "/opendesign/visibility/tools",
            headers=headers,
        )

    assert response.status_code == 401
    assert "tools" not in response.json()
    assert "correct-token" not in response.text


@pytest.mark.asyncio
async def test_tokenless_visibility_control_does_not_disable_mcp_tools(monkeypatch) -> None:
    monkeypatch.delenv("OPENDESIGN_MCP_CONTROL_TOKEN", raising=False)
    app = create_app()

    async with Client(app) as client:
        tools = await client.list_tools()

    assert {tool.name for tool in tools} == {
        "health_check",
        "run_rfem_script",
        "inspect_rfem_api",
    }


INVALID_PAYLOADS = [
    {"toolName": "run_rfem_script"},
    {"toolName": "run_rfem_script", "enabled": "false"},
    {"toolName": "run_rfem_script", "enabled": 0},
    {"toolName": "run_rfem_script", "enabled": None},
    {"toolName": "run_rfem_script", "key": "tool:run_rfem_script", "enabled": False},
    {"toolName": "run_rfem_script", "enabled": False, "unknown": True},
    {"toolName": "run_rfem_script", "enabled": False, "policy": "block"},
    {"toolName": "run_rfem_script", "enabled": True, "approvalMode": "auto"},
]


@pytest.mark.asyncio
@pytest.mark.parametrize("payload", INVALID_PAYLOADS)
async def test_visibility_post_rejects_non_strict_payload(monkeypatch, payload) -> None:
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", "correct-token")
    app = create_app()

    async with asgi_client(app) as client:
        response = await client.post(
            "/opendesign/visibility/tools",
            headers={"Authorization": "Bearer correct-token"},
            json=payload,
        )

    assert response.status_code == 400
    assert "correct-token" not in response.text


@pytest.mark.asyncio
async def test_json_false_disables_tool_and_returns_snapshot(monkeypatch) -> None:
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", "correct-token")
    app = create_app()

    async with asgi_client(app) as client:
        response = await client.post(
            "/opendesign/visibility/tools",
            headers={"Authorization": "Bearer correct-token"},
            json={"toolName": "run_rfem_script", "enabled": False},
        )

    assert response.status_code == 200
    snapshot = response.json()["snapshot"]
    tools = {tool["name"]: tool for tool in snapshot["tools"]}
    assert tools["run_rfem_script"]["enabled"] is False

    async with Client(app) as client:
        listed = await client.list_tools()

    assert "run_rfem_script" not in {tool.name for tool in listed}


@pytest.mark.asyncio
async def test_visibility_snapshot_includes_official_tool_annotations(monkeypatch) -> None:
    monkeypatch.setenv("OPENDESIGN_MCP_CONTROL_TOKEN", "correct-token")
    app = create_app()

    async with asgi_client(app) as client:
        response = await client.get(
            "/opendesign/visibility/tools",
            headers={"Authorization": "Bearer correct-token"},
        )

    assert response.status_code == 200
    tools = {tool["name"]: tool for tool in response.json()["tools"]}
    for tool in tools.values():
        assert isinstance(tool["annotations"]["readOnlyHint"], bool)
        assert isinstance(tool["annotations"]["destructiveHint"], bool)
