from __future__ import annotations

import json
from types import SimpleNamespace
from typing import Any, TypedDict

import pytest
from langchain.agents.middleware.types import ToolCallRequest
from langchain_core.messages import ToolMessage
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command
from pydantic import BaseModel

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


class HitlState(TypedDict, total=False):
    result: str
    status: str


class EditArgs(BaseModel):
    value: int


def capability() -> Capability:
    return Capability(
        capabilityId="software_write",
        providerId="software",
        domain="engineering_software",
        resourceType="desktop_software",
        actions=["update"],
        risks=["write"],
        execution="mcp",
    )


def registry() -> CapabilityRegistry:
    return CapabilityRegistry(capabilities=[capability()])


def runtime(
    *,
    revision: int = 3,
    provider_status: str = "running",
    enabled: bool = True,
) -> ToolRuntimeState:
    return ToolRuntimeState(
        revision=revision,
        providers=[ProviderRuntime(providerId="software", status=provider_status)],
        tools=[
            ToolRuntime(
                toolName="software_update",
                capabilityId="software_write",
                providerId="software",
                action="update",
                risks=["write"],
                enabled=enabled,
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


def create_hitl_graph(
    *,
    read_runtime,
    tool: object | None = None,
):
    middleware = FinalInterruptPolicyMiddleware(
        inventory=inventory(),
        read_capabilities=registry,
        read_runtime=read_runtime,
        environment="development",
    )

    def call_tool(state: HitlState) -> dict[str, Any]:
        request = ToolCallRequest(
            tool_call={
                "id": "call_1",
                "name": "software_update",
                "args": {"value": 1},
            },
            tool=tool,
            state={
                "policy": policy(),
                "threadId": "thread-1",
                "runId": "run-1",
                "toolCallCounts": {},
            },
            runtime=None,
        )

        def handler(next_request: ToolCallRequest) -> ToolMessage:
            return ToolMessage(
                content=json.dumps(
                    {
                        "executed": True,
                        "args": next_request.tool_call["args"],
                    }
                ),
                tool_call_id=next_request.tool_call["id"],
                name=next_request.tool_call["name"],
                status="success",
            )

        result = middleware.wrap_tool_call(request, handler)
        return {"result": result.content, "status": result.status}

    return (
        StateGraph(HitlState)
        .add_node("tool", call_tool)
        .add_edge(START, "tool")
        .add_edge("tool", END)
        .compile(checkpointer=InMemorySaver())
    )


def thread_config(thread_id: str) -> dict[str, dict[str, str]]:
    return {"configurable": {"thread_id": thread_id}}


def approve(runtime_revision: int = 3) -> Command:
    return Command(
        resume={
            "decisions": [{"type": "approve"}],
            "runtimeRevision": runtime_revision,
        }
    )


def test_hitl_interrupt_and_same_thread_resume_executes_tool() -> None:
    graph = create_hitl_graph(read_runtime=lambda: runtime())
    first = graph.invoke({}, thread_config("thread-1"))

    interrupt_payload = first["__interrupt__"][0].value
    assert interrupt_payload["toolName"] == "software_update"
    assert interrupt_payload["runtimeRevision"] == 3

    resumed = graph.invoke(approve(), thread_config("thread-1"))

    assert resumed["status"] == "success"
    assert json.loads(resumed["result"])["executed"] is True


def test_hitl_resume_from_different_thread_does_not_execute_original_tool() -> None:
    graph = create_hitl_graph(read_runtime=lambda: runtime())
    graph.invoke({}, thread_config("thread-1"))

    wrong_thread = graph.invoke(approve(), thread_config("thread-2"))

    assert "__interrupt__" in wrong_thread
    state = graph.get_state(thread_config("thread-1"))
    assert state.next == ("tool",)


def test_hitl_rejects_runtime_revision_changed_before_resume() -> None:
    current_runtime = runtime(revision=3)
    graph = create_hitl_graph(read_runtime=lambda: current_runtime)
    graph.invoke({}, thread_config("thread-1"))
    current_runtime = runtime(revision=4)

    resumed = graph.invoke(approve(runtime_revision=3), thread_config("thread-1"))

    assert resumed["status"] == "error"
    assert json.loads(resumed["result"])["errorClass"] == "runtime_revision_changed"


def test_hitl_rejects_provider_stopped_before_resume() -> None:
    current_runtime = runtime()
    graph = create_hitl_graph(read_runtime=lambda: current_runtime)
    graph.invoke({}, thread_config("thread-1"))
    current_runtime = runtime(revision=4, provider_status="stopped")

    resumed = graph.invoke(approve(), thread_config("thread-1"))

    assert resumed["status"] == "error"
    assert json.loads(resumed["result"])["errorClass"] == "provider_stopped"


def test_hitl_rejects_tool_disabled_before_resume() -> None:
    current_runtime = runtime()
    graph = create_hitl_graph(read_runtime=lambda: current_runtime)
    graph.invoke({}, thread_config("thread-1"))
    current_runtime = runtime(revision=4, enabled=False)

    resumed = graph.invoke(approve(), thread_config("thread-1"))

    assert resumed["status"] == "error"
    assert json.loads(resumed["result"])["errorClass"] == "tool_disabled"


def test_hitl_rejects_invalid_edited_args_before_execute() -> None:
    graph = create_hitl_graph(
        read_runtime=lambda: runtime(),
        tool=SimpleNamespace(args_schema=EditArgs),
    )
    graph.invoke({}, thread_config("thread-1"))

    resumed = graph.invoke(
        Command(
            resume={
                "decisions": [
                    {
                        "type": "edit",
                        "edited_action": {
                            "name": "software_update",
                            "args": {"value": "not-an-int"},
                        },
                    }
                ],
                "runtimeRevision": 3,
            }
        ),
        thread_config("thread-1"),
    )

    assert resumed["status"] == "error"
    assert json.loads(resumed["result"])["errorClass"] == "validation_error"
