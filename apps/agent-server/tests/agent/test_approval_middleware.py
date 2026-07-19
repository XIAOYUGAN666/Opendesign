from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pytest
from langchain.agents.middleware import ModelResponse
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.tools import tool

import app.agent.params.middleware.approval.middleware as approval_module
from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.params.middleware.approval.types import ReviewDecision
from app.agent.params.middleware.approval.state import ApprovalMiddlewareState
from app.agent.params.middleware.approval.types import ToolIdentity
from app.agent.params.middleware.runtime_mcp import RuntimeMCPRegistry, RuntimeMCPToolEntry
from app.agent.params.model.environment import ModelEnvironment


CONNECTOR_ID = "ci_0123456789abcdef0123456789abcdef"
ADAPTER_NAME = f"{CONNECTOR_ID}_run_rfem_script"


@tool
def run_rfem_script(code: str) -> str:
    """Run RFEM code."""
    return code


def registry() -> RuntimeMCPRegistry:
    tool_instance = run_rfem_script.model_copy(update={"name": ADAPTER_NAME})
    tool_instance.metadata = {"annotations": {"title": "Run RFEM script"}}
    return RuntimeMCPRegistry(
        tools_by_adapter_name={
            ADAPTER_NAME: RuntimeMCPToolEntry(
                identity=ToolIdentity(CONNECTOR_ID, "run_rfem_script"),
                adapter_tool_name=ADAPTER_NAME,
                native_tool_name="run_rfem_script",
                connector_instance_id=CONNECTOR_ID,
                transport="http",
                url="http://127.0.0.1:8765/mcp",
                tool=tool_instance,
                metadata=tool_instance.metadata,
                risk="write",
            )
        }
    )


@dataclass
class FakeRegistryService:
    value: RuntimeMCPRegistry

    async def get_registry_for_runtime(self, runtime):
        return self.value

    async def refresh_registry_for_runtime(self, runtime):
        return self.value


@dataclass
class FakeRuntime:
    context: AgentRuntimeContext = field(default_factory=AgentRuntimeContext)
    store: object | None = None


@dataclass
class FakeModelRequest:
    state: dict[str, Any]
    runtime: FakeRuntime
    tools: list[Any]


@dataclass
class FakeToolRequest:
    tool_call: dict[str, Any]
    state: dict[str, Any]
    runtime: FakeRuntime
    tool: Any = None


def call(call_id: str = "call-1") -> dict[str, Any]:
    return {"id": call_id, "name": ADAPTER_NAME, "args": {"code": "print(1)"}, "type": "tool_call"}


def evaluation(call_id: str = "call-1", outcome: str = "auto_allow") -> dict[str, Any]:
    return {
        "tool_call_id": call_id,
        "connector_instance_id": CONNECTOR_ID,
        "tool_name": "run_rfem_script",
        "adapter_tool_name": ADAPTER_NAME,
        "mode": "auto",
        "outcome": outcome,
        "source": "reviewer",
        "risk": "write",
        "risk_codes": ["NONE"],
        "reason": "fixture",
        "reserved_action": False,
    }


def middleware(*, reviewer: object | None = None) -> ApprovalPolicyMiddleware:
    return ApprovalPolicyMiddleware(
        registry_service=FakeRegistryService(registry()),
        model_environment=None,
        reviewer=reviewer,
    )


@pytest.mark.asyncio
async def test_before_agent_freezes_explicit_or_checkpoint_mode_and_resets_run_state() -> None:
    explicit = await middleware().abefore_agent(
        {}, FakeRuntime(context=AgentRuntimeContext(approval_mode="manual"))
    )
    checkpoint = await middleware().abefore_agent(
        {"task_approval_mode": "skip", "auto_review_failure_streak": 2, "auto_degraded": True},
        FakeRuntime(),
    )

    assert explicit == {
        "task_approval_mode": "manual",
        "active_run_approval_mode": "manual",
        "auto_review_failure_streak": 0,
        "auto_degraded": False,
    }
    assert checkpoint["task_approval_mode"] == "skip"
    assert checkpoint["auto_review_failure_streak"] == 0
    assert middleware().state_schema is ApprovalMiddlewareState


@pytest.mark.asyncio
async def test_model_without_external_calls_does_not_review() -> None:
    class Reviewer:
        async def ainvoke(self, messages):
            raise AssertionError("reviewer must not be called")

    request = FakeModelRequest(
        state={"messages": [HumanMessage(content="hello")]}, runtime=FakeRuntime(), tools=[]
    )

    async def handler(_):
        return ModelResponse(result=[AIMessage(content="done")])

    assert isinstance(await middleware(reviewer=Reviewer()).awrap_model_call(request, handler), ModelResponse)


@pytest.mark.asyncio
async def test_model_evaluations_are_written_atomically_with_model_response() -> None:
    class Reviewer:
        async def ainvoke(self, messages):
            return {
                "parsed": ReviewDecision(
                    decision="allow", risk_codes=["NONE"], reason="ok"
                ),
                "raw": object(),
            }

    request = FakeModelRequest(
        state={
            "messages": [HumanMessage(content="run a RFEM script")],
            "active_run_approval_mode": "auto",
        },
        runtime=FakeRuntime(),
        tools=[],
    )

    async def handler(_):
        return ModelResponse(result=[AIMessage(content="", tool_calls=[call()])])

    result = await middleware(reviewer=Reviewer()).awrap_model_call(request, handler)

    assert isinstance(result, ExtendedModelResponse)
    assert result.command.update["approval_evaluations"][0]["tool_call_id"] == "call-1"
    assert result.command.update["approval_evaluations"][0]["outcome"] == "auto_allow"


@pytest.mark.asyncio
async def test_after_model_builds_fresh_official_hitl_and_derives_resolution(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: list[dict[str, Any]] = []

    class Official:
        def __init__(self, *, interrupt_on):
            captured.append(interrupt_on)

        async def aafter_model(self, state, runtime):
            return {
                "messages": [
                    ToolMessage(content="ignored", tool_call_id="call-1", name=ADAPTER_NAME, status="error")
                ]
            }

    monkeypatch.setattr(approval_module, "HumanInTheLoopMiddleware", Official)
    state = {
        "messages": [AIMessage(content="", tool_calls=[call()])],
        "approval_evaluations": [evaluation(outcome="human_required")],
    }

    update = await middleware().aafter_model(state, FakeRuntime())

    assert captured == [{ADAPTER_NAME: {"allowed_decisions": ["approve", "reject"], "description": "Run RFEM script"}}]
    assert update["human_approval_resolutions"] == [{"tool_call_id": "call-1", "decision": "reject"}]


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome, expected_handler", [("blocked", False), ("auto_deny", False), ("auto_allow", True)])
async def test_tool_gate_enforces_evaluation_before_handler(outcome: str, expected_handler: bool) -> None:
    request = FakeToolRequest(
        tool_call=call(),
        state={"approval_evaluations": [evaluation(outcome=outcome)]},
        runtime=FakeRuntime(),
        tool=registry().tools_by_adapter_name[ADAPTER_NAME].tool,
    )
    called = False

    async def handler(_):
        nonlocal called
        called = True
        return ToolMessage(content="ran", tool_call_id="call-1", name=ADAPTER_NAME)

    result = await middleware().awrap_tool_call(request, handler)

    assert called is expected_handler
    assert result.status == ("success" if expected_handler else "error")


@pytest.mark.asyncio
async def test_human_gate_requires_exact_approve_resolution() -> None:
    request = FakeToolRequest(
        tool_call=call(),
        state={
            "approval_evaluations": [evaluation(outcome="human_required")],
            "human_approval_resolutions": [{"tool_call_id": "call-1", "decision": "approve"}],
        },
        runtime=FakeRuntime(),
        tool=registry().tools_by_adapter_name[ADAPTER_NAME].tool,
    )

    async def handler(_):
        return ToolMessage(content="ran", tool_call_id="call-1", name=ADAPTER_NAME)

    assert (await middleware().awrap_tool_call(request, handler)).content == "ran"
