from __future__ import annotations

import json
import pickle
from typing import Any

from langchain.agents.middleware import ModelRequest
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.middleware.dynamic_capability_tools import (
    DynamicCapabilityToolsMiddleware,
)
from app.agent.middleware.final_interrupt import FinalInterruptPolicyMiddleware
from app.agent.middleware.tool_budget import ToolBudgetMiddleware
from app.agent.middleware.tool_error_policy import ToolErrorPolicyMiddleware
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)
from app.agent.tools.dynamic_runtime import (
    DynamicRuntimeProvider,
    DynamicToolRuntime,
)
from app.agent.tools.inventory import ToolInventory
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState


class FakeDynamicTool:
    def __init__(
        self,
        name: str,
        *,
        metadata: dict[str, object] | None = None,
    ) -> None:
        self.name = name
        self.description = f"Dynamic tool {name}"
        self.metadata = metadata or {}
        self.calls: list[dict[str, object]] = []

    def invoke(self, arguments: dict[str, object]) -> str:
        self.calls.append(arguments)
        return f"called:{self.name}"


class FakeSessionManager:
    def __init__(self, tools_by_revision: dict[int, list[FakeDynamicTool]]) -> None:
        self.tools_by_revision = tools_by_revision
        self.calls: list[tuple[str, str, int]] = []

    async def load_runtime_tools(
        self,
        providers: list[DynamicRuntimeProvider],
    ) -> tuple[list[FakeDynamicTool], list[object]]:
        tools: list[FakeDynamicTool] = []
        for provider in providers:
            self.calls.append(
                (provider.providerId, provider.endpoint, provider.runtimeRevision)
            )
            tools.extend(self.tools_by_revision.get(provider.runtimeRevision, []))
        return tools, []


def tool_metadata(
    *,
    capability_id: str = "dynamic_software",
    provider_id: str = "provider-a",
    action: str = "read",
    risks: list[str] | None = None,
) -> dict[str, object]:
    return {
        "capabilityId": capability_id,
        "providerId": provider_id,
        "action": action,
        "risks": risks or ["read"],
    }


def capabilities(
    *,
    action: str = "read",
    risks: list[str] | None = None,
) -> CapabilityRegistry:
    return CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="dynamic_software",
                providerId="provider-a",
                domain="engineering_software",
                resourceType="desktop_software",
                actions=[action],
                risks=risks or ["read"],
                execution="mcp",
            )
        ]
    )


def runtime_state(
    *,
    revision: int = 1,
    tool_name: str = "dynamic_lookup",
    capability_id: str = "dynamic_software",
    provider_status: str = "running",
    enabled: bool = True,
) -> ToolRuntimeState:
    return ToolRuntimeState(
        revision=revision,
        providers=[ProviderRuntime(providerId="provider-a", status=provider_status)],
        tools=[
            ToolRuntime(
                toolName=tool_name,
                capabilityId=capability_id,
                providerId="provider-a",
                action="read",
                risks=["read"],
                enabled=enabled,
                execution="mcp",
            )
        ],
    )


def policy(
    *,
    action: str = "read",
    risks: list[str] | None = None,
    max_calls: int = 2,
    requires_approval: bool = False,
) -> HarnessPolicy:
    return HarnessPolicy(
        allowedDomains=["engineering_software"],
        allowedActions=[action],
        allowedRisks=risks or ["read"],
        toolBudget=ToolBudget(maxToolCalls=max_calls),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=requires_approval),
        routePolicy=RoutePolicy(route="deep_agent"),
    )


def state(
    *,
    revision: int = 1,
    tool_name: str = "dynamic_lookup",
    tool_action: str = "read",
    tool_risks: list[str] | None = None,
    requires_approval: bool = False,
    max_calls: int = 2,
) -> dict[str, Any]:
    runtime = runtime_state(
        revision=revision,
        tool_name=tool_name,
    )
    return {
        "policy": policy(
            action=tool_action,
            risks=tool_risks,
            max_calls=max_calls,
            requires_approval=requires_approval,
        ),
        "capabilityRegistry": capabilities(action=tool_action, risks=tool_risks),
        "toolRuntimeState": runtime,
        "visibleToolNames": [],
        "hiddenToolsWithReasons": [],
        "toolCallCounts": {},
        "dynamicProviders": [
            {
                "providerId": "provider-a",
                "endpoint": "http://127.0.0.1:8123/mcp",
                "sessionMode": "stateful",
                "runtimeRevision": runtime.revision,
            }
        ],
    }


def middleware_for(
    tools_by_revision: dict[int, list[FakeDynamicTool]],
) -> tuple[DynamicCapabilityToolsMiddleware, FakeSessionManager]:
    session_manager = FakeSessionManager(tools_by_revision)
    runtime = DynamicToolRuntime(session_manager=session_manager)
    return DynamicCapabilityToolsMiddleware(runtime), session_manager


def test_new_runtime_tool_appears_without_graph_rebuild() -> None:
    dynamic_tool = FakeDynamicTool(
        "dynamic_lookup",
        metadata=tool_metadata(),
    )
    middleware, _ = middleware_for({1: [dynamic_tool]})
    request = ModelRequest(
        model=object(),
        messages=[],
        tools=[],
        state=state(),
    )
    captured: dict[str, Any] = {}

    def handler(next_request: ModelRequest) -> str:
        captured["tools"] = [tool.name for tool in next_request.tools]
        captured["state"] = next_request.state
        return "ok"

    assert middleware.wrap_model_call(request, handler) == "ok"
    assert captured["tools"] == ["dynamic_lookup"]
    assert captured["state"]["visibleToolNames"] == ["dynamic_lookup"]
    assert captured["state"]["toolMetadataByName"]["dynamic_lookup"] == {
        "capability_id": "dynamic_software",
        "provider_id": "provider-a",
        "action": "read",
        "risks": ["read"],
    }


def test_dynamic_tool_inventory_in_state_is_checkpoint_safe() -> None:
    dynamic_tool = FakeDynamicTool(
        "dynamic_lookup",
        metadata=tool_metadata(),
    )
    middleware, _ = middleware_for({1: [dynamic_tool]})
    request = ModelRequest(
        model=object(),
        messages=[],
        tools=[],
        state=state(),
    )
    captured: dict[str, Any] = {}

    def handler(next_request: ModelRequest) -> str:
        captured["state"] = next_request.state
        return "ok"

    assert middleware.wrap_model_call(request, handler) == "ok"
    inventory = captured["state"]["inventory"]
    assert inventory.by_name("dynamic_lookup").handler is None
    pickle.dumps(inventory)


def test_dynamic_tool_missing_capability_metadata_is_hidden() -> None:
    dynamic_tool = FakeDynamicTool("dynamic_lookup", metadata={})
    middleware, _ = middleware_for({1: [dynamic_tool]})
    request = ModelRequest(
        model=object(),
        messages=[],
        tools=[],
        state=state(),
    )
    captured: dict[str, Any] = {}

    def handler(next_request: ModelRequest) -> str:
        captured["tools"] = [tool.name for tool in next_request.tools]
        captured["state"] = next_request.state
        return "ok"

    middleware.wrap_model_call(request, handler)

    assert captured["tools"] == []
    assert captured["state"]["visibleToolNames"] == []
    assert captured["state"]["hiddenToolsWithReasons"] == [
        {"tool_name": "dynamic_lookup", "reason": "missing_tool_metadata"}
    ]


def test_wrap_tool_call_binds_discovered_handler() -> None:
    dynamic_tool = FakeDynamicTool(
        "dynamic_lookup",
        metadata=tool_metadata(),
    )
    middleware, _ = middleware_for({1: [dynamic_tool]})
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "dynamic_lookup", "args": {"x": 1}},
        tool=None,
        state=state(),
        runtime=None,
    )
    captured: dict[str, Any] = {}

    def handler(next_request: ToolCallRequest) -> ToolMessage:
        captured["tool"] = next_request.tool
        return ToolMessage(
            content=next_request.tool.invoke(next_request.tool_call["args"]),
            tool_call_id=next_request.tool_call["id"],
            name=next_request.tool_call["name"],
            status="success",
        )

    result = middleware.wrap_tool_call(request, handler)

    assert result.status == "success"
    assert result.content == "called:dynamic_lookup"
    assert captured["tool"] is dynamic_tool
    assert dynamic_tool.calls == [{"x": 1}]


def test_provider_revision_change_invalidates_dynamic_cache() -> None:
    first = FakeDynamicTool("dynamic_lookup", metadata=tool_metadata())
    second = FakeDynamicTool("dynamic_lookup_v2", metadata=tool_metadata())
    middleware, session_manager = middleware_for({1: [first], 2: [second]})

    for revision in [1, 1, 2]:
        request = ModelRequest(
            model=object(),
            messages=[],
            tools=[],
            state=state(
                revision=revision,
                tool_name="dynamic_lookup" if revision == 1 else "dynamic_lookup_v2",
            ),
        )
        middleware.wrap_model_call(request, lambda next_request: "ok")

    assert session_manager.calls == [
        ("provider-a", "http://127.0.0.1:8123/mcp", 1),
        ("provider-a", "http://127.0.0.1:8123/mcp", 2),
    ]


def test_dynamic_tool_still_obeys_budget_policy() -> None:
    dynamic_tool = FakeDynamicTool("dynamic_lookup", metadata=tool_metadata())
    middleware, _ = middleware_for({1: [dynamic_tool]})
    budget = ToolBudgetMiddleware(ToolBudget(maxToolCalls=0))
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "dynamic_lookup", "args": {}},
        tool=None,
        state=state(max_calls=0),
        runtime=None,
    )

    result = middleware.wrap_tool_call(
        request,
        lambda bound_request: budget.wrap_tool_call(
            bound_request,
            lambda next_request: ToolMessage(
                content=next_request.tool.invoke(next_request.tool_call["args"]),
                tool_call_id=next_request.tool_call["id"],
                name=next_request.tool_call["name"],
                status="success",
            ),
        ),
    )

    assert result.status == "error"
    assert "budget exhausted" in result.content.lower()
    assert dynamic_tool.calls == []


def test_dynamic_tool_preserves_shared_state_for_budget_counts() -> None:
    dynamic_tool = FakeDynamicTool("dynamic_lookup", metadata=tool_metadata())
    middleware, _ = middleware_for({1: [dynamic_tool]})
    budget = ToolBudgetMiddleware(ToolBudget(maxToolCalls=2))
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "dynamic_lookup", "args": {}},
        tool=None,
        state=state(),
        runtime=None,
    )

    result = middleware.wrap_tool_call(
        request,
        lambda bound_request: budget.wrap_tool_call(
            bound_request,
            lambda next_request: ToolMessage(
                content=next_request.tool.invoke(next_request.tool_call["args"]),
                tool_call_id=next_request.tool_call["id"],
                name=next_request.tool_call["name"],
                status="success",
            ),
        ),
    )

    assert result.status == "success"
    assert request.state["toolCallCounts"] == {"dynamic_lookup": 1}


def test_dynamic_tool_still_obeys_final_interrupt_policy() -> None:
    dynamic_tool = FakeDynamicTool(
        "dynamic_update",
        metadata=tool_metadata(action="update", risks=["write"]),
    )
    middleware, _ = middleware_for({1: [dynamic_tool]})
    current_state = state(
        tool_name="dynamic_update",
        tool_action="update",
        tool_risks=["write"],
        requires_approval=True,
    )
    final_interrupt = FinalInterruptPolicyMiddleware(
        inventory=ToolInventory(items=[]),
        read_capabilities=lambda: current_state["capabilityRegistry"],
        read_runtime=lambda: current_state["toolRuntimeState"],
        environment="development",
        interrupt_func=lambda payload: {"type": "reject", "feedback": "not now"},
    )
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "dynamic_update", "args": {"value": 1}},
        tool=None,
        state=current_state,
        runtime=None,
    )

    result = middleware.wrap_tool_call(
        request,
        lambda bound_request: final_interrupt.wrap_tool_call(
            bound_request,
            lambda next_request: ToolMessage(
                content=next_request.tool.invoke(next_request.tool_call["args"]),
                tool_call_id=next_request.tool_call["id"],
                name=next_request.tool_call["name"],
                status="success",
            ),
        ),
    )

    assert result.status == "error"
    assert json.loads(result.content)["decision"] == "reject"
    assert dynamic_tool.calls == []


def test_dynamic_tool_still_obeys_error_policy() -> None:
    dynamic_tool = FakeDynamicTool("dynamic_lookup", metadata=tool_metadata())
    middleware, _ = middleware_for({1: [dynamic_tool]})
    error_policy = ToolErrorPolicyMiddleware()
    request = ToolCallRequest(
        tool_call={"id": "call_1", "name": "dynamic_lookup", "args": {}},
        tool=None,
        state=state(),
        runtime=None,
    )

    result = middleware.wrap_tool_call(
        request,
        lambda bound_request: error_policy.wrap_tool_call(
            bound_request,
            lambda next_request: (_ for _ in ()).throw(RuntimeError("network down")),
        ),
    )

    assert result.status == "error"
    assert json.loads(result.content)["errorClass"] == "network_error"
