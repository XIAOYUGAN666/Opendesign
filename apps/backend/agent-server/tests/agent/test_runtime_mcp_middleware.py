from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest
from langchain_core.messages import ToolMessage
from langchain_core.tools import tool
from langgraph.runtime import ExecutionInfo, Runtime

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.approval.types import ToolIdentity
from app.agent.params.middleware.approval.types import canonical_hash
from app.agent.params.middleware.runtime import (
    RuntimeMCPToolNameConflictError,
    RuntimeMCPToolsMiddleware,
    classify_tool_risk,
)
from app.agent.params.middleware.runtime import (
    RuntimeMCPConfigSnapshot,
    RuntimeMCPServerConfig,
)


CONNECTOR_ID = "ci_0123456789abcdef0123456789abcdef"
OTHER_CONNECTOR_ID = "ci_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa"


@tool
def static_tool() -> str:
    """A native tool."""
    return "static"


@tool
def native_run_rfem_script(code: str) -> str:
    """Run a RFEM script."""
    return code


def adapter_tool(name: str, *, annotations: dict[str, Any] | None = None):
    result = native_run_rfem_script.model_copy(update={"name": name})
    result.metadata = {"annotations": annotations or {}}
    return result


@dataclass
class FakeModelRequest:
    runtime: Runtime
    tools: list[Any]

    def override(self, **kwargs: Any) -> "FakeModelRequest":
        return FakeModelRequest(
            runtime=kwargs.get("runtime", self.runtime),
            tools=kwargs.get("tools", self.tools),
        )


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


class FakeConfigSource:
    def __init__(self, snapshot: RuntimeMCPConfigSnapshot) -> None:
        self.snapshot = snapshot

    async def aget_snapshot(self) -> RuntimeMCPConfigSnapshot:
        return self.snapshot


class FakeClient:
    def __init__(self, server_name: str, tools_by_server: dict[str, list[Any] | Exception]) -> None:
        self.server_name = server_name
        self.tools_by_server = tools_by_server

    async def get_tools(self, *, server_name: str | None = None) -> list[Any]:
        result = self.tools_by_server[server_name or self.server_name]
        if isinstance(result, Exception):
            raise result
        return result


def snapshot_with_servers(*servers: RuntimeMCPServerConfig) -> RuntimeMCPConfigSnapshot:
    return RuntimeMCPConfigSnapshot(path=Path(".mcp.json"), mtime_ns=1, servers=servers)


def server(connector_instance_id: str = CONNECTOR_ID) -> RuntimeMCPServerConfig:
    return RuntimeMCPServerConfig(
        connector_instance_id=connector_instance_id,
        transport="http",
        url="http://127.0.0.1:8765/mcp",
    )


def runtime_with_run_id(run_id: str) -> Runtime:
    return Runtime(
        context=AgentRuntimeContext(),
        execution_info=ExecutionInfo(
            checkpoint_id="checkpoint", checkpoint_ns="", task_id="task", run_id=run_id
        ),
    )


def create_middleware(
    *,
    servers: tuple[RuntimeMCPServerConfig, ...] = (server(),),
    tools_by_server: dict[str, list[Any] | Exception] | None = None,
) -> RuntimeMCPToolsMiddleware:
    tool_map = tools_by_server or {CONNECTOR_ID: [adapter_tool(f"{CONNECTOR_ID}_run_rfem_script")]}
    return RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(*servers)),
        client_factory=lambda connections: FakeClient(next(iter(connections)), tool_map),
    )


def test_risk_classifier_fails_unknown_annotations_safe() -> None:
    assert classify_tool_risk(None) == "unknown"
    assert classify_tool_risk({"readOnlyHint": True}) == "read_only"
    assert classify_tool_risk({"readOnlyHint": False, "destructiveHint": False}) == "write"
    assert classify_tool_risk({"readOnlyHint": False, "destructiveHint": True}) == "destructive"


@pytest.mark.asyncio
async def test_discovery_keeps_native_and_adapter_names() -> None:
    middleware = create_middleware()

    registry = await middleware.discover_registry()

    entry = registry.tools_by_adapter_name[f"{CONNECTOR_ID}_run_rfem_script"]
    assert entry.identity == ToolIdentity(CONNECTOR_ID, "run_rfem_script")
    assert entry.adapter_tool_name == f"{CONNECTOR_ID}_run_rfem_script"
    assert entry.native_tool_name == "run_rfem_script"
    assert entry.connector_instance_id == CONNECTOR_ID
    assert entry.annotation_revision == canonical_hash({"annotations": {}})
    assert entry.risk == "unknown"


@pytest.mark.asyncio
async def test_discovery_rejects_adapter_name_without_exact_connector_prefix() -> None:
    middleware = create_middleware(
        tools_by_server={CONNECTOR_ID: [adapter_tool("run_rfem_script")]}
    )

    with pytest.raises(ValueError, match="adapter tool name"):
        await middleware.discover_registry()


@pytest.mark.asyncio
async def test_discovery_rejects_duplicate_adapter_names() -> None:
    duplicate_name = f"{CONNECTOR_ID}_run_rfem_script"
    middleware = create_middleware(
        tools_by_server={
            CONNECTOR_ID: [adapter_tool(duplicate_name), adapter_tool(duplicate_name)],
        },
    )

    with pytest.raises(RuntimeMCPToolNameConflictError, match="run_rfem_script"):
        await middleware.discover_registry()


@pytest.mark.asyncio
async def test_discovery_isolates_unavailable_connector() -> None:
    middleware = create_middleware(
        servers=(server(), server(OTHER_CONNECTOR_ID)),
        tools_by_server={
            CONNECTOR_ID: [adapter_tool(f"{CONNECTOR_ID}_run_rfem_script")],
            OTHER_CONNECTOR_ID: ConnectionError("down"),
        },
    )

    registry = await middleware.discover_registry()

    assert list(registry.tools_by_adapter_name) == [f"{CONNECTOR_ID}_run_rfem_script"]


@pytest.mark.asyncio
async def test_registry_is_cached_per_run_and_model_call_injects_tools() -> None:
    calls = 0

    def client_factory(connections: dict[str, dict[str, Any]]) -> FakeClient:
        nonlocal calls
        calls += 1
        return FakeClient(
            next(iter(connections)),
            {CONNECTOR_ID: [adapter_tool(f"{CONNECTOR_ID}_run_rfem_script")]},
        )

    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server())),
        client_factory=client_factory,
    )
    runtime = runtime_with_run_id("one-run")
    request = FakeModelRequest(runtime=runtime, tools=[static_tool])

    first = await middleware.get_registry_for_runtime(runtime)
    second = await middleware.get_registry_for_runtime(runtime)

    async def handler(updated: FakeModelRequest) -> list[str]:
        return [item.name for item in updated.tools]

    assert first is second
    assert calls == 1
    assert await middleware.awrap_model_call(request, handler) == [
        "static_tool",
        f"{CONNECTOR_ID}_run_rfem_script",
    ]


@pytest.mark.asyncio
async def test_registry_cache_isolates_distinct_run_ids() -> None:
    calls = 0

    def client_factory(connections: dict[str, dict[str, Any]]) -> FakeClient:
        nonlocal calls
        calls += 1
        return FakeClient(
            next(iter(connections)),
            {CONNECTOR_ID: [adapter_tool(f"{CONNECTOR_ID}_run_rfem_script")]},
        )

    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server())),
        client_factory=client_factory,
    )
    first_runtime = runtime_with_run_id("first-run")
    second_runtime = runtime_with_run_id("second-run")

    first = await middleware.get_registry_for_runtime(first_runtime)
    second = await middleware.get_registry_for_runtime(second_runtime)

    assert first is not second
    assert await middleware.get_registry_for_runtime(first_runtime) is first
    assert calls == 2


@pytest.mark.asyncio
async def test_registry_cache_evicts_the_oldest_run_at_its_capacity() -> None:
    calls = 0
    capacity = 128

    def client_factory(connections: dict[str, dict[str, Any]]) -> FakeClient:
        nonlocal calls
        calls += 1
        return FakeClient(
            next(iter(connections)),
            {CONNECTOR_ID: [adapter_tool(f"{CONNECTOR_ID}_run_rfem_script")]},
        )

    middleware = RuntimeMCPToolsMiddleware(
        config_source=FakeConfigSource(snapshot_with_servers(server())),
        client_factory=client_factory,
        max_run_registries=capacity,
    )
    first_runtime = runtime_with_run_id("first-run")

    first = await middleware.get_registry_for_runtime(first_runtime)
    for index in range(capacity - 1):
        await middleware.get_registry_for_runtime(runtime_with_run_id(f"run-{index}"))

    assert len(middleware._run_registries) == capacity

    await middleware.get_registry_for_runtime(runtime_with_run_id("overflow-run"))

    assert len(middleware._run_registries) == capacity
    assert "first-run" not in middleware._run_registries
    rediscovered_first = await middleware.get_registry_for_runtime(first_runtime)

    assert rediscovered_first is not first
    assert calls == capacity + 2


@pytest.mark.asyncio
async def test_model_call_rejects_native_adapter_name_collision() -> None:
    adapter_name = f"{CONNECTOR_ID}_run_rfem_script"
    colliding_native_tool = static_tool.model_copy(update={"name": adapter_name})
    middleware = create_middleware()
    request = FakeModelRequest(
        runtime=runtime_with_run_id("collision"), tools=[colliding_native_tool]
    )

    async def handler(_: FakeModelRequest) -> None:
        raise AssertionError("conflict must not reach model")

    with pytest.raises(RuntimeMCPToolNameConflictError, match="run_rfem_script"):
        await middleware.awrap_model_call(request, handler)


@pytest.mark.asyncio
async def test_tool_execution_only_overrides_discovered_mcp_tool() -> None:
    discovered = adapter_tool(f"{CONNECTOR_ID}_run_rfem_script")
    middleware = create_middleware(tools_by_server={CONNECTOR_ID: [discovered]})
    runtime = runtime_with_run_id("execute")
    request = FakeToolRequest(
        runtime=runtime,
        tool_call={
            "id": "call-1",
            "name": f"{CONNECTOR_ID}_run_rfem_script",
            "args": {"code": "print(1)"},
            "type": "tool_call",
        },
    )

    async def handler(updated: FakeToolRequest) -> str:
        assert updated.tool is discovered
        assert updated.tool_call == request.tool_call
        return "executed"

    assert await middleware.awrap_tool_call(request, handler) == "executed"


@pytest.mark.asyncio
async def test_tool_execution_passes_through_native_tool() -> None:
    middleware = create_middleware()
    request = FakeToolRequest(
        runtime=runtime_with_run_id("native"),
        tool_call={"id": "call-1", "name": "static_tool", "args": {}, "type": "tool_call"},
        tool=static_tool,
    )

    async def handler(updated: FakeToolRequest) -> ToolMessage:
        assert updated is request
        return ToolMessage(content="native", tool_call_id="call-1", name="static_tool")

    assert (await middleware.awrap_tool_call(request, handler)).content == "native"


def test_runtime_source_contains_no_custom_hitl_or_edit_decisions() -> None:
    source = Path(__file__).parents[2] / "app/agent/params/middleware/runtime/mcp.py"
    text = source.read_text(encoding="utf-8")

    assert "from langgraph.types import interrupt" not in text
    assert "interrupt_fn" not in text
    assert '"edit"' not in text
    assert '"respond"' not in text
