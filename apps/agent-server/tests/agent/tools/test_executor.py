from __future__ import annotations

import pytest

from app.agent.capabilities.models import Capability, CapabilityRegistry
from app.agent.policy.models import (
    ApprovalPolicy,
    FailurePolicy,
    HarnessPolicy,
    RoutePolicy,
    ToolBudget,
)
from app.agent.tools.executor import GovernedToolExecutor, ToolExecutionRejected
from app.agent.tools.inventory import ToolInventory
from app.agent.tools.metadata import ToolMetadata
from app.agent.tools.runtime_state import ProviderRuntime, ToolRuntime, ToolRuntimeState


class Handler:
    def __init__(self) -> None:
        self.calls: list[dict[str, object]] = []

    def invoke(self, arguments: dict[str, object]) -> dict[str, object]:
        self.calls.append(arguments)
        return {"ok": True, "arguments": arguments}


def capabilities() -> CapabilityRegistry:
    return CapabilityRegistry(
        capabilities=[
            Capability(
                capabilityId="rfem_software",
                providerId="provider-a",
                domain="engineering_software",
                resourceType="desktop_software",
                actions=["read", "execute"],
                risks=["read", "external_effect"],
                execution="mcp",
            )
        ]
    )


def runtime(*, enabled: bool = True, provider_status: str = "running") -> ToolRuntimeState:
    return ToolRuntimeState(
        version=1,
        revision=4,
        providers=[ProviderRuntime(providerId="provider-a", status=provider_status)],
        tools=[
            ToolRuntime(
                toolName="rfem_read_model",
                capabilityId="rfem_software",
                providerId="provider-a",
                action="read",
                risks=["read"],
                enabled=enabled,
                execution="mcp",
            )
        ],
    )


def policy(*, max_calls: int = 2, allowed_actions: list[str] | None = None) -> HarnessPolicy:
    return HarnessPolicy(
        allowedDomains=["engineering_software"],
        allowedActions=allowed_actions or ["read"],
        allowedRisks=["read"],
        toolBudget=ToolBudget(maxToolCalls=max_calls, maxCallsPerTool={"rfem_read_model": max_calls}),
        failurePolicy=FailurePolicy(),
        approvalPolicy=ApprovalPolicy(requiresApproval=False),
        routePolicy=RoutePolicy(route="deterministic", workflow="software_read"),
    )


def inventory(handler: Handler) -> ToolInventory:
    return ToolInventory.from_metadata(
        [
            ToolMetadata(
                name="rfem_read_model",
                capabilityId="rfem_software",
                providerId="provider-a",
                action="read",
                risks=["read"],
                execution="mcp",
                schemaKnownAtStartup=True,
            )
        ],
        handlers={"rfem_read_model": handler},
    )


@pytest.mark.asyncio
async def test_executor_runs_handler_after_runtime_policy_guards() -> None:
    handler = Handler()
    executor = GovernedToolExecutor(
        inventory=inventory(handler),
        read_capabilities=capabilities,
        read_runtime=lambda: runtime(),
        policy=policy(),
    )

    result = await executor.execute("rfem_read_model", {"model": "active"})

    assert result == {"ok": True, "arguments": {"model": "active"}}
    assert handler.calls == [{"model": "active"}]


@pytest.mark.asyncio
async def test_executor_rejects_stopped_provider_before_handler() -> None:
    handler = Handler()
    executor = GovernedToolExecutor(
        inventory=inventory(handler),
        read_capabilities=capabilities,
        read_runtime=lambda: runtime(provider_status="stopped"),
        policy=policy(),
    )

    with pytest.raises(ToolExecutionRejected) as exc_info:
        await executor.execute("rfem_read_model", {})

    assert exc_info.value.error_class == "provider_stopped"
    assert handler.calls == []


@pytest.mark.asyncio
async def test_executor_rejects_runtime_disabled_tool_before_handler() -> None:
    handler = Handler()
    executor = GovernedToolExecutor(
        inventory=inventory(handler),
        read_capabilities=capabilities,
        read_runtime=lambda: runtime(enabled=False),
        policy=policy(),
    )

    with pytest.raises(ToolExecutionRejected) as exc_info:
        await executor.execute("rfem_read_model", {})

    assert exc_info.value.error_class == "tool_disabled"
    assert handler.calls == []


@pytest.mark.asyncio
async def test_executor_rejects_policy_blocked_action() -> None:
    handler = Handler()
    executor = GovernedToolExecutor(
        inventory=inventory(handler),
        read_capabilities=capabilities,
        read_runtime=lambda: runtime(),
        policy=policy(allowed_actions=["execute"]),
    )

    with pytest.raises(ToolExecutionRejected) as exc_info:
        await executor.execute("rfem_read_model", {})

    assert exc_info.value.error_class == "policy_blocked"
    assert handler.calls == []


@pytest.mark.asyncio
async def test_executor_rejects_budget_exhaustion() -> None:
    handler = Handler()
    executor = GovernedToolExecutor(
        inventory=inventory(handler),
        read_capabilities=capabilities,
        read_runtime=lambda: runtime(),
        policy=policy(max_calls=0),
    )

    with pytest.raises(ToolExecutionRejected) as exc_info:
        await executor.execute("rfem_read_model", {})

    assert exc_info.value.error_class == "budget_exhausted"
    assert handler.calls == []
