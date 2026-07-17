from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langgraph.runtime import ExecutionInfo, Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.runtime_mcp import (
    HITLDecisionError,
    McpReviewPolicy,
    RuntimeMCPToolNameConflictError,
    RuntimeMCPRegistry,
    RuntimeMCPToolEntry,
    RuntimeMCPToolsMiddleware,
    policy_from_metadata,
)
from app.agent.params.middleware.runtime_mcp_config import (
    RuntimeMCPConfigSnapshot,
    RuntimeMCPServerConfig,
)


@tool
def static_tool() -> str:
    """Static tool."""
    return "static"


@tool
def dynamic_tool() -> str:
    """Dynamic MCP tool."""
    return "dynamic"


@tool("source_cad_health_check")
def source_cad_health_check() -> str:
    """Source CAD health check fixture."""
    return "source"


@tool("target_analysis_health_check")
def target_analysis_health_check() -> str:
    """Target analysis health check fixture."""
    return "target"


@tool("duplicate_server_tool")
def duplicate_server_tool() -> str:
    """Duplicate adapter tool name fixture."""
    return "duplicate"


@tool
def run_rfem_script(code: str) -> str:
    """Dynamic RFEM MCP tool fixture."""
    return code


run_rfem_script.metadata = {
    "annotations": {
        "title": "Run RFEM script",
        "readOnlyHint": False,
        "destructiveHint": True,
        "idempotentHint": False,
        "openWorldHint": True,
    }
}


@dataclass
class FakeModelRequest:
    runtime: Runtime
    tools: list[Any]

    def override(self, **kwargs: Any) -> "FakeModelRequest":
        return FakeModelRequest(
            runtime=kwargs.get("runtime", self.runtime),
            tools=kwargs.get("tools", self.tools),
        )


class FakeConfigSource:
    def __init__(self, snapshot: RuntimeMCPConfigSnapshot) -> None:
        self.snapshot = snapshot

    def get_snapshot(self) -> RuntimeMCPConfigSnapshot:
        return self.snapshot

    async def aget_snapshot(self) -> RuntimeMCPConfigSnapshot:
        return self.snapshot


class AsyncOnlyConfigSource:
    def __init__(self, snapshot: RuntimeMCPConfigSnapshot) -> None:
        self.snapshot = snapshot

    def get_snapshot(self) -> RuntimeMCPConfigSnapshot:
        raise AssertionError("discover_registry must use async config loading")

    async def aget_snapshot(self) -> RuntimeMCPConfigSnapshot:
        return self.snapshot


class FakeClient:
    def __init__(
        self,
        *,
        server_name: str,
        tools_by_server: dict[str, list[Any] | Exception],
    ) -> None:
        self.server_name = server_name
        self.tools_by_server = tools_by_server

    async def get_tools(self, *, server_name: str | None = None) -> list[Any]:
        selected = server_name or self.server_name
        result = self.tools_by_server[selected]
        if isinstance(result, Exception):
            raise result
        return result


@dataclass
class FakeToolRequest:
    tool_call: dict[str, Any]
    runtime: Runtime
    tool: Any | None = None

    def override(self, **kwargs: Any) -> "FakeToolRequest":
        return FakeToolRequest(
            tool_call=kwargs.get("tool_call", self.tool_call),
            runtime=kwargs.get("runtime", self.runtime),
            tool=kwargs.get("tool", self.tool),
        )


def tool_names(tools: list[Any]) -> list[str]:
    return [tool.name for tool in tools]


def snapshot_with_servers(*servers: RuntimeMCPServerConfig) -> RuntimeMCPConfigSnapshot:
    return RuntimeMCPConfigSnapshot(
        path=Path("D:/AI/Opendesign/apps/agent-server/.mcp.json"),
        mtime_ns=1,
        servers=servers,
    )


def runtime_with_run_id(run_id: str) -> Runtime:
    return Runtime(
        context=AgentRuntimeContext(),
        execution_info=ExecutionInfo(
            checkpoint_id="checkpoint",
            checkpoint_ns="",
            task_id="task",
            run_id=run_id,
        ),
    )


@pytest.mark.asyncio
async def test_discover_registry_collects_tools_by_server() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [dynamic_tool]},
        ),
    )

    registry = await middleware.discover_registry()

    assert isinstance(registry, RuntimeMCPRegistry)
    assert set(registry.tools_by_name) == {"dynamic_tool"}
    entry = registry.tools_by_name["dynamic_tool"]
    assert isinstance(entry, RuntimeMCPToolEntry)
    assert entry.server_name == "dlubal_rfem"
    assert entry.transport == "http"
    assert entry.url == "http://127.0.0.1:8765/mcp"
    assert entry.tool is dynamic_tool


@pytest.mark.asyncio
async def test_discover_registry_preserves_two_server_prefixed_tool_identities() -> None:
    source = RuntimeMCPServerConfig(
        name="source_cad",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    target = RuntimeMCPServerConfig(
        name="target_analysis",
        transport="http",
        url="http://127.0.0.1:8766/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(source, target)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={
                "source_cad": [source_cad_health_check],
                "target_analysis": [target_analysis_health_check],
            },
        ),
    )
    request = FakeModelRequest(
        runtime=runtime_with_run_id("prefixed-identities"),
        tools=[static_tool],
    )

    registry = await middleware.discover_registry()

    assert set(registry.tools_by_name) == {
        "source_cad_health_check",
        "target_analysis_health_check",
    }
    assert registry.tools_by_name["source_cad_health_check"].server_name == "source_cad"
    assert (
        registry.tools_by_name["target_analysis_health_check"].server_name
        == "target_analysis"
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        return tool_names(updated.tools)

    assert await middleware.awrap_model_call(request, handler) == [
        "static_tool",
        "source_cad_health_check",
        "target_analysis_health_check",
    ]


@pytest.mark.asyncio
async def test_discover_registry_rejects_duplicate_prefixed_mcp_tool_names() -> None:
    first = RuntimeMCPServerConfig(
        name="first",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    second = RuntimeMCPServerConfig(
        name="second",
        transport="http",
        url="http://127.0.0.1:8766/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(first, second)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={
                "first": [duplicate_server_tool],
                "second": [duplicate_server_tool],
            },
        ),
    )

    with pytest.raises(RuntimeMCPToolNameConflictError, match="duplicate_server_tool") as exc_info:
        await middleware.discover_registry()

    assert "first" in str(exc_info.value)
    assert "second" in str(exc_info.value)
    assert "127.0.0.1" not in str(exc_info.value)


@pytest.mark.asyncio
async def test_awrap_model_call_rejects_prefixed_mcp_name_collision_with_native_tool() -> None:
    server = RuntimeMCPServerConfig(
        name="source_cad",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"source_cad": [static_tool]},
        ),
    )
    request = FakeModelRequest(
        runtime=runtime_with_run_id("native-name-conflict"),
        tools=[static_tool],
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        raise AssertionError(f"conflicting tools must not reach the model: {updated}")

    with pytest.raises(RuntimeMCPToolNameConflictError, match="static_tool") as exc_info:
        await middleware.awrap_model_call(request, handler)

    assert "source_cad" in str(exc_info.value)
    assert "127.0.0.1" not in str(exc_info.value)


@pytest.mark.asyncio
async def test_discover_registry_loads_config_asynchronously() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=AsyncOnlyConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": []},
        ),
    )

    registry = await middleware.discover_registry()

    assert registry.tools_by_name == {}


@pytest.mark.asyncio
async def test_discover_registry_isolates_failed_servers() -> None:
    good = RuntimeMCPServerConfig(
        name="good",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    bad = RuntimeMCPServerConfig(
        name="bad",
        transport="http",
        url="http://127.0.0.1:8766/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(good, bad)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={
                "good": [dynamic_tool],
                "bad": ConnectionError("down"),
            },
        ),
    )

    registry = await middleware.discover_registry()

    assert set(registry.tools_by_name) == {"dynamic_tool"}


@pytest.mark.asyncio
async def test_get_registry_for_runtime_reuses_same_run_registry() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    calls = 0

    def client_factory(connections: dict[str, dict[str, Any]]) -> FakeClient:
        nonlocal calls
        calls += 1
        return FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [dynamic_tool]},
        )

    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=client_factory,
    )
    runtime = runtime_with_run_id("run-1")

    first = await middleware.get_registry_for_runtime(runtime)
    second = await middleware.get_registry_for_runtime(runtime)

    assert first is second
    assert calls == 1


@pytest.mark.asyncio
async def test_awrap_model_call_injects_runtime_mcp_registry_tools() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [dynamic_tool]},
        ),
    )
    request = FakeModelRequest(
        runtime=runtime_with_run_id("run-1"),
        tools=[static_tool],
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        return tool_names(updated.tools)

    assert await middleware.awrap_model_call(request, handler) == [
        "static_tool",
        "dynamic_tool",
    ]


@pytest.mark.asyncio
async def test_awrap_model_call_keeps_native_tools_when_mcp_unavailable() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": ConnectionError("down")},
        ),
    )
    request = FakeModelRequest(
        runtime=runtime_with_run_id("run-1"),
        tools=[static_tool],
    )

    async def handler(updated: FakeModelRequest) -> list[str]:
        return tool_names(updated.tools)

    assert await middleware.awrap_model_call(request, handler) == ["static_tool"]


@pytest.mark.asyncio
async def test_awrap_tool_call_passes_native_tool_when_mcp_unavailable() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": ConnectionError("down")},
        ),
    )
    request = FakeToolRequest(
        runtime=runtime_with_run_id("run-1"),
        tool_call={
            "name": "static_tool",
            "args": {},
            "id": "call-1",
            "type": "tool_call",
        },
        tool=static_tool,
    )

    async def handler(updated: FakeToolRequest) -> ToolMessage:
        return ToolMessage(
            content=f"handled {updated.tool_call['name']}",
            tool_call_id=str(updated.tool_call["id"]),
            name=str(updated.tool_call["name"]),
            status="success",
        )

    result = await middleware.awrap_tool_call(request, handler)

    assert isinstance(result, ToolMessage)
    assert result.content == "handled static_tool"
    assert result.status == "success"


@pytest.mark.asyncio
async def test_awrap_tool_call_executes_registry_tool() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [dynamic_tool]},
        ),
        interrupt_fn=lambda payload: {"decisions": [{"type": "approve"}]},
    )
    runtime = runtime_with_run_id("run-1")
    await middleware.get_registry_for_runtime(runtime)
    request = FakeToolRequest(
        runtime=runtime,
        tool_call={
            "name": "dynamic_tool",
            "args": {},
            "id": "call-1",
            "type": "tool_call",
        },
    )

    async def handler(updated: FakeToolRequest) -> str:
        assert updated.tool is dynamic_tool
        return str(updated.tool_call["name"])

    assert await middleware.awrap_tool_call(request, handler) == "dynamic_tool"


@pytest.mark.asyncio
async def test_prefixed_destructive_tool_interrupts_before_execution_and_preserves_identity() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    events: list[str] = []

    def approve_after_interrupt(payload: dict[str, Any]) -> dict[str, Any]:
        assert events == []
        assert payload["action_requests"][0]["name"] == "dlubal_rfem_run_rfem_script"
        return {"decisions": [{"type": "approve"}]}

    prefixed_tool = run_rfem_script.model_copy(
        update={"name": "dlubal_rfem_run_rfem_script"}
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [prefixed_tool]},
        ),
        interrupt_fn=approve_after_interrupt,
    )
    runtime = runtime_with_run_id("prefixed-approve")
    await middleware.get_registry_for_runtime(runtime)
    request = FakeToolRequest(
        runtime=runtime,
        tool_call={
            "name": "dlubal_rfem_run_rfem_script",
            "args": {"code": "print(1)"},
            "id": "call-prefixed-approve",
            "type": "tool_call",
        },
    )

    async def handler(updated: FakeToolRequest) -> str:
        events.append(str(updated.tool_call["name"]))
        assert updated.tool is prefixed_tool
        return "executed"

    assert await middleware.awrap_tool_call(request, handler) == "executed"
    assert events == ["dlubal_rfem_run_rfem_script"]


@pytest.mark.asyncio
async def test_rejected_prefixed_destructive_tool_never_reaches_handler() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    prefixed_tool = run_rfem_script.model_copy(
        update={"name": "dlubal_rfem_run_rfem_script"}
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [prefixed_tool]},
        ),
        interrupt_fn=lambda payload: {"decisions": [{"type": "reject"}]},
    )
    runtime = runtime_with_run_id("prefixed-reject")
    await middleware.get_registry_for_runtime(runtime)
    request = FakeToolRequest(
        runtime=runtime,
        tool_call={
            "name": "dlubal_rfem_run_rfem_script",
            "args": {"code": "print(1)"},
            "id": "call-prefixed-reject",
            "type": "tool_call",
        },
    )

    async def handler(updated: FakeToolRequest) -> str:
        raise AssertionError(f"rejected tool must not execute: {updated}")

    result = await middleware.awrap_tool_call(request, handler)

    assert isinstance(result, ToolMessage)
    assert result.name == "dlubal_rfem_run_rfem_script"
    assert result.tool_call_id == "call-prefixed-reject"


def test_edit_keeps_prefixed_destructive_tool_name() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        interrupt_fn=lambda payload: {
            "decisions": [
                {
                    "type": "edit",
                    "edited_action": {
                        "name": "dlubal_rfem_run_rfem_script",
                        "args": {"code": "print(2)"},
                    },
                }
            ]
        }
    )

    result = middleware.apply_human_decision(
        tool_call={
            "name": "dlubal_rfem_run_rfem_script",
            "args": {"code": "print(1)"},
            "id": "call-prefixed-edit",
            "type": "tool_call",
        },
        policy=McpReviewPolicy(
            should_interrupt=True,
            allowed_decisions=("approve", "edit", "reject"),
        ),
        metadata={"title": "Run RFEM script"},
    )

    assert result["name"] == "dlubal_rfem_run_rfem_script"
    assert result["args"] == {"code": "print(2)"}


@pytest.mark.asyncio
async def test_destructive_annotation_discovery_requires_approve_or_reject() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [run_rfem_script]},
        ),
        interrupt_fn=lambda payload: {"decisions": [{"type": "reject"}]},
    )
    runtime = runtime_with_run_id("run-destructive")
    registry = await middleware.get_registry_for_runtime(runtime)

    entry = registry.tools_by_name["run_rfem_script"]
    assert entry.policy == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "reject"),
    )
    request = FakeToolRequest(
        runtime=runtime,
        tool_call={
            "name": "run_rfem_script",
            "args": {"code": "print(1)"},
            "id": "call-reject",
            "type": "tool_call",
        },
    )

    async def handler(updated: FakeToolRequest) -> ToolMessage:
        raise AssertionError(f"rejected tool must not run: {updated}")

    result = await middleware.awrap_tool_call(request, handler)

    assert isinstance(result, ToolMessage)
    assert result.status == "error"


@pytest.mark.asyncio
async def test_runtime_mcp_error_tool_message_is_not_rfem_string_parsed() -> None:
    server = RuntimeMCPServerConfig(
        name="dlubal_rfem",
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )
    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server)),
        client_factory=lambda connections: FakeClient(
            server_name=next(iter(connections)),
            tools_by_server={"dlubal_rfem": [run_rfem_script]},
        ),
        interrupt_fn=lambda payload: {"decisions": [{"type": "approve"}]},
    )
    runtime = runtime_with_run_id("run-tool-error")
    await middleware.get_registry_for_runtime(runtime)
    request = FakeToolRequest(
        runtime=runtime,
        tool_call={
            "name": "run_rfem_script",
            "args": {"code": "print(1)"},
            "id": "call-error",
            "type": "tool_call",
        },
    )
    expected = ToolMessage(
        content="RFEM is unavailable; check that RFEM 6 is running.",
        tool_call_id="call-error",
        name="run_rfem_script",
        status="error",
    )

    async def handler(updated: FakeToolRequest) -> ToolMessage:
        assert updated.tool is run_rfem_script
        return expected

    result = await middleware.awrap_tool_call(request, handler)

    assert result is expected
    assert result.status == "error"


def test_policy_allows_readonly_without_interrupt() -> None:
    assert policy_from_metadata({"readOnlyHint": True}) == McpReviewPolicy(
        should_interrupt=False,
        allowed_decisions=(),
    )


def test_policy_allows_edit_for_non_destructive_writes() -> None:
    assert policy_from_metadata(
        {"readOnlyHint": False, "destructiveHint": False}
    ) == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "edit", "reject"),
    )


def test_policy_denies_edit_for_destructive_or_missing_metadata() -> None:
    assert policy_from_metadata(
        {"readOnlyHint": False, "destructiveHint": True}
    ) == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "reject"),
    )
    assert policy_from_metadata({}) == McpReviewPolicy(
        should_interrupt=True,
        allowed_decisions=("approve", "reject"),
    )


def test_reject_decision_returns_tool_message() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        interrupt_fn=lambda payload: {"decisions": [{"type": "reject"}]},
    )
    result = middleware.apply_human_decision(
        tool_call={
            "name": "dynamic_tool",
            "args": {},
            "id": "call-1",
            "type": "tool_call",
        },
        policy=McpReviewPolicy(
            should_interrupt=True,
            allowed_decisions=("approve", "reject"),
        ),
        metadata={"title": "Dynamic Tool"},
    )

    assert isinstance(result, ToolMessage)
    assert result.tool_call_id == "call-1"
    assert result.status == "error"
    assert "rejected" in str(result.content).lower()


@pytest.mark.parametrize(
    "resume_payload, match",
    [
        ({}, "decisions"),
        ({"decisions": []}, "decisions"),
        ("Approved by user", "expected a dict"),
        ({"decisions": ["approve"]}, "expected a dict"),
    ],
)
def test_invalid_resume_payload_raises_hitl_decision_error(
    resume_payload: Any,
    match: str,
) -> None:
    middleware = RuntimeMCPToolsMiddleware(interrupt_fn=lambda payload: resume_payload)

    with pytest.raises(HITLDecisionError, match=match):
        middleware.apply_human_decision(
            tool_call={
                "name": "dynamic_tool",
                "args": {},
                "id": "call-1",
                "type": "tool_call",
            },
            policy=McpReviewPolicy(
                should_interrupt=True,
                allowed_decisions=("approve", "reject"),
            ),
            metadata={"title": "Dynamic Tool"},
        )


def test_respond_decision_is_invalid_for_runtime_mcp_tools() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        interrupt_fn=lambda payload: {"decisions": [{"type": "respond"}]},
    )

    with pytest.raises(HITLDecisionError, match="respond"):
        middleware.apply_human_decision(
            tool_call={
                "name": "dynamic_tool",
                "args": {},
                "id": "call-1",
                "type": "tool_call",
            },
            policy=McpReviewPolicy(
                should_interrupt=True,
                allowed_decisions=("approve", "reject"),
            ),
            metadata={"title": "Dynamic Tool"},
        )


def test_edit_decision_updates_tool_args() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        interrupt_fn=lambda payload: {
            "decisions": [
                {
                    "type": "edit",
                    "edited_action": {
                        "name": "dynamic_tool",
                        "args": {"value": 2},
                    },
                }
            ]
        },
    )

    result = middleware.apply_human_decision(
        tool_call={
            "name": "dynamic_tool",
            "args": {"value": 1},
            "id": "call-1",
            "type": "tool_call",
        },
        policy=McpReviewPolicy(
            should_interrupt=True,
            allowed_decisions=("approve", "edit", "reject"),
        ),
        metadata={"title": "Dynamic Tool"},
    )

    assert isinstance(result, dict)
    assert result["args"] == {"value": 2}


def test_edit_cannot_change_tool_name() -> None:
    middleware = RuntimeMCPToolsMiddleware(
        interrupt_fn=lambda payload: {
            "decisions": [
                {
                    "type": "edit",
                    "edited_action": {
                        "name": "other_tool",
                        "args": {},
                    },
                }
            ]
        },
    )

    with pytest.raises(HITLDecisionError, match="tool name"):
        middleware.apply_human_decision(
            tool_call={
                "name": "dynamic_tool",
                "args": {"value": 1},
                "id": "call-1",
                "type": "tool_call",
            },
            policy=McpReviewPolicy(
                should_interrupt=True,
                allowed_decisions=("approve", "edit", "reject"),
            ),
            metadata={"title": "Dynamic Tool"},
        )
