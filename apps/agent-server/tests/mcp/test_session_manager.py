from __future__ import annotations

from typing import Any

import pytest

from app.mcp.session_manager import McpRuntimeProviderSpec, McpSessionManager
from app.tool_registry.schema import ToolProviderSnapshot


class FakeSessionContext:
    def __init__(self, session: str, events: list[str]) -> None:
        self.session = session
        self.events = events

    async def __aenter__(self) -> str:
        self.events.append(f"enter:{self.session}")
        return self.session

    async def __aexit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        self.events.append(f"exit:{self.session}")


class FakeMcpClient:
    events: list[str] = []

    def __init__(self, config: dict[str, dict[str, Any]]) -> None:
        self.provider_id = next(iter(config))

    async def get_tools(self) -> list[str]:
        FakeMcpClient.events.append(f"get_tools:{self.provider_id}")
        return [f"{self.provider_id}.stateless_tool"]

    def session(self, provider_id: str) -> FakeSessionContext:
        FakeMcpClient.events.append(f"session:{provider_id}")
        return FakeSessionContext(f"{provider_id}.session", FakeMcpClient.events)


def provider(provider_id: str, *, session_mode: str) -> ToolProviderSnapshot:
    return ToolProviderSnapshot.model_validate(
        {
            "id": provider_id,
            "name": provider_id,
            "kind": "mcp",
            "status": "running",
            "endpoint": f"http://127.0.0.1:8765/{provider_id}/mcp",
            "sessionMode": session_mode,
        }
    )


def runtime_provider(provider_id: str, *, revision: int) -> McpRuntimeProviderSpec:
    return McpRuntimeProviderSpec(
        providerId=provider_id,
        endpoint=f"http://127.0.0.1:8765/{provider_id}/mcp",
        sessionMode="stateful",
        runtimeRevision=revision,
    )


@pytest.mark.asyncio
async def test_stateless_provider_uses_get_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeMcpClient.events = []
    monkeypatch.setattr("app.mcp.session_manager.MultiServerMCPClient", FakeMcpClient)
    manager = McpSessionManager()

    tools, failures = await manager.load_tools([provider("docs", session_mode="stateless")])

    assert tools == ["docs.stateless_tool"]
    assert failures == []
    assert FakeMcpClient.events == ["get_tools:docs"]


@pytest.mark.asyncio
async def test_stateful_provider_uses_persistent_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    FakeMcpClient.events = []
    monkeypatch.setattr("app.mcp.session_manager.MultiServerMCPClient", FakeMcpClient)
    monkeypatch.setattr(
        "app.mcp.session_manager.load_mcp_tools",
        lambda session: [f"{session}.stateful_tool"],
    )
    manager = McpSessionManager()

    tools, failures = await manager.load_tools(
        [provider("dlubal-rfem-mcp_server", session_mode="stateful")]
    )

    assert tools == ["dlubal-rfem-mcp_server.session.stateful_tool"]
    assert failures == []
    assert FakeMcpClient.events == [
        "session:dlubal-rfem-mcp_server",
        "enter:dlubal-rfem-mcp_server.session",
    ]

    await manager.aclose()

    assert FakeMcpClient.events[-1] == "exit:dlubal-rfem-mcp_server.session"


@pytest.mark.asyncio
async def test_stateful_runtime_provider_reopens_when_revision_changes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    FakeMcpClient.events = []
    monkeypatch.setattr("app.mcp.session_manager.MultiServerMCPClient", FakeMcpClient)
    monkeypatch.setattr(
        "app.mcp.session_manager.load_mcp_tools",
        lambda session: [f"{session}.stateful_tool"],
    )
    manager = McpSessionManager()

    await manager.load_runtime_tools([runtime_provider("provider-a", revision=1)])
    await manager.load_runtime_tools([runtime_provider("provider-a", revision=1)])
    await manager.load_runtime_tools([runtime_provider("provider-a", revision=2)])

    assert FakeMcpClient.events == [
        "session:provider-a",
        "enter:provider-a.session",
        "exit:provider-a.session",
        "session:provider-a",
        "enter:provider-a.session",
    ]
