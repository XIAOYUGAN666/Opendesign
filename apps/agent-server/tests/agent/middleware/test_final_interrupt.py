from __future__ import annotations

import json
from collections.abc import Callable

import pytest
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.middleware.final_interrupt import FinalInterruptPolicyMiddleware
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)
from app.agent.tools.inventory import ToolInventory, ToolInventoryItem
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState


def capability(*, profiles: dict[str, object] | None = None) -> Capability:
    return Capability(
        capabilityId="software_write",
        providerId="software",
        domain="engineering_software",
        resourceType="desktop_software",
        actions=["update"],
        risks=["write"],
        execution="mcp",
        profiles=profiles or {},
    )


def registry() -> CapabilityRegistry:
    return CapabilityRegistry(capabilities=[capability()])


def registry_with_interrupt_config() -> CapabilityRegistry:
    return CapabilityRegistry(
        capabilities=[
            capability(
                profiles={
                    "interrupt": {
                        "required": True,
                        "allowedDecisions": ["approve", "reject"],
                        "requireReason": "Provider restricted approval.",
                    }
                }
            )
        ]
    )


def running_runtime(*, revision: int = 3) -> ToolRuntimeState:
    return ToolRuntimeState(
        revision=revision,
        providers=[ProviderRuntime(providerId="software", status="running")],
        tools=[
            ToolRuntime(
                toolName="software_update",
                capabilityId="software_write",
                providerId="software",
                action="update",
                risks=["write"],
                enabled=True,
                execution="mcp",
            )
        ],
    )


def stopped_runtime() -> ToolRuntimeState:
    return ToolRuntimeState(
        revision=4,
        providers=[ProviderRuntime(providerId="software", status="stopped")],
        tools=[
            ToolRuntime(
                toolName="software_update",
                capabilityId="software_write",
                providerId="software",
                action="update",
                risks=["write"],
                enabled=True,
                execution="mcp",
            )
        ],
    )


def inventory() -> ToolInventory:
    return ToolInventory(
        items=[
            ToolInventoryItem(
                name="software_update",
                capabilityId="software_write",
                providerId="software",
                action="update",
                risks=["write"],
                execution="mcp",
                schemaKnownAtStartup=True,
            )
        ]
    )


def policy() -> HarnessPolicy:
    return HarnessPolicy(
        allowedDomains=["engineering_software"],
        allowedActions=["update"],
        allowedRisks=["write"],
        toolBudget=ToolBudget(maxToolCalls=2),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=True),
        routePolicy=RoutePolicy(route="deep_agent"),
    )


def request(*, args: dict[str, object] | None = None) -> ToolCallRequest:
    return ToolCallRequest(
        tool_call={
            "id": "call_1",
            "name": "software_update",
            "args": args or {"value": 1},
        },
        tool=None,
        state={
            "policy": policy(),
            "threadId": "thread-1",
            "runId": "run-1",
            "toolCallCounts": {},
        },
        runtime=None,
    )


def middleware(
    *,
    interrupt_result: dict,
    read_runtime: Callable[[], ToolRuntimeState] | None = None,
    read_capabilities: Callable[[], CapabilityRegistry] | None = None,
) -> tuple[FinalInterruptPolicyMiddleware, list[dict]]:
    payloads: list[dict] = []

    def fake_interrupt(payload: dict) -> dict:
        payloads.append(payload)
        return interrupt_result

    return (
        FinalInterruptPolicyMiddleware(
            inventory=inventory(),
            read_capabilities=read_capabilities or registry,
            read_runtime=read_runtime or running_runtime,
            environment="development",
            interrupt_func=fake_interrupt,
        ),
        payloads,
    )


def success_handler(captured: dict) -> Callable[[ToolCallRequest], ToolMessage]:
    def handler(next_request: ToolCallRequest) -> ToolMessage:
        captured["args"] = next_request.tool_call["args"]
        return ToolMessage(
            content="executed",
            tool_call_id=next_request.tool_call["id"],
            name=next_request.tool_call["name"],
            status="success",
        )

    return handler


def test_final_interrupt_approve_executes_after_interrupt() -> None:
    captured = {}
    policy_middleware, payloads = middleware(interrupt_result={"type": "approve"})

    result = policy_middleware.wrap_tool_call(request(), success_handler(captured))

    assert result.status == "success"
    assert captured["args"] == {"value": 1}
    assert payloads[0]["toolName"] == "software_update"
    assert payloads[0]["allowedDecisions"] == [
        "approve",
        "edit",
        "reject",
        "respond",
    ]
    assert payloads[0]["runtimeRevision"] == 3


def test_final_interrupt_edit_revalidates_name_and_uses_edited_args() -> None:
    captured = {}
    policy_middleware, _ = middleware(
        interrupt_result={
            "type": "edit",
            "edited_action": {
                "name": "software_update",
                "args": {"value": 2},
            },
        }
    )

    result = policy_middleware.wrap_tool_call(request(), success_handler(captured))

    assert result.status == "success"
    assert captured["args"] == {"value": 2}


def test_final_interrupt_reject_returns_structured_rejection_without_execute() -> None:
    policy_middleware, _ = middleware(
        interrupt_result={"type": "reject", "feedback": "Do not change the model."}
    )

    result = policy_middleware.wrap_tool_call(
        request(),
        lambda next_request: (_ for _ in ()).throw(AssertionError("should not execute")),
    )

    assert result.status == "error"
    assert json.loads(result.content)["decision"] == "reject"


def test_final_interrupt_respond_returns_human_response_without_execute() -> None:
    policy_middleware, _ = middleware(
        interrupt_result={"type": "respond", "response": "Ask me for the span first."}
    )

    result = policy_middleware.wrap_tool_call(
        request(),
        lambda next_request: (_ for _ in ()).throw(AssertionError("should not execute")),
    )

    assert result.status == "success"
    assert json.loads(result.content)["response"] == "Ask me for the span first."


def test_final_interrupt_revalidates_runtime_after_resume() -> None:
    runtimes = [running_runtime(), stopped_runtime()]
    policy_middleware, _ = middleware(
        interrupt_result={"type": "approve"},
        read_runtime=lambda: runtimes.pop(0),
    )

    result = policy_middleware.wrap_tool_call(
        request(),
        lambda next_request: (_ for _ in ()).throw(AssertionError("should not execute")),
    )

    assert result.status == "error"
    assert json.loads(result.content)["errorClass"] == "provider_stopped"


def test_final_interrupt_rejects_disallowed_resume_decision() -> None:
    policy_middleware, payloads = middleware(
        interrupt_result={
            "type": "edit",
            "edited_action": {"name": "software_update", "args": {"value": 2}},
        },
        read_capabilities=registry_with_interrupt_config,
    )

    result = policy_middleware.wrap_tool_call(
        request(),
        lambda next_request: (_ for _ in ()).throw(AssertionError("should not execute")),
    )

    assert payloads[0]["allowedDecisions"] == ["approve", "reject"]
    assert result.status == "error"
    assert json.loads(result.content)["errorClass"] == "invalid_resume"


@pytest.mark.asyncio
async def test_final_interrupt_approve_executes_async_handler() -> None:
    policy_middleware, _ = middleware(interrupt_result={"type": "approve"})

    async def handler(next_request: ToolCallRequest) -> ToolMessage:
        return ToolMessage(
            content="executed",
            tool_call_id=next_request.tool_call["id"],
            name=next_request.tool_call["name"],
            status="success",
        )

    result = await policy_middleware.awrap_tool_call(request(), handler)

    assert result.status == "success"
