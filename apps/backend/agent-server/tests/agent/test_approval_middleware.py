from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from langchain.agents.middleware import ModelResponse
from langchain.agents.middleware.types import ExtendedModelResponse
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

import app.agent.params.middleware.approval.middleware as approval_module
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.run_context import EffectiveRunContext
from app.project_runtime.workspace_draft import DraftReference


class Store:
    def __init__(self) -> None:
        self.values: dict[tuple[tuple[str, ...], str], dict[str, object]] = {}

    async def aget(self, namespace, key):
        value = self.values.get((namespace, key))
        return None if value is None else SimpleNamespace(value=value)

    async def aput(self, namespace, key, value, **_kwargs):
        self.values[(namespace, key)] = value


class Registry:
    async def get_registry_for_runtime(self, _runtime):
        return PluginToolCatalog(tools_by_adapter_name={})

    async def refresh_registry_for_runtime(self, _runtime):
        return PluginToolCatalog(tools_by_adapter_name={})


@dataclass
class Runtime:
    store: object


@dataclass
class ModelRequest:
    state: dict[str, Any]
    runtime: Runtime
    tools: list[Any]


@dataclass
class ToolRequest:
    state: dict[str, Any]
    runtime: Runtime
    tool_call: dict[str, Any]


def effective(profile: str = "ask_user") -> dict[str, object]:
    return EffectiveRunContext(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        project_id=uuid4(),
        workspace_binding_version=1,
        workspace_snapshot_id=uuid4(),
        workspace_run_lease_id=uuid4(),
        sandbox_generation=1,
        sandbox_network_mode="online" if profile == "full_access" else "offline",
        permission_profile=profile,
        permission_profile_revision=1,
        reviewer_route=(
            "human"
            if profile == "ask_user"
            else "automatic"
            if profile == "auto_review"
            else "none"
        ),
    ).storage_value()


def write_call(call_id: str = "call-1") -> dict[str, object]:
    return {
        "id": call_id,
        "name": "write_file",
        "args": {"file_path": "/workspace/result.txt", "content": "safe"},
    }


def execute_call(call_id: str = "call-1") -> dict[str, object]:
    return {"id": call_id, "name": "execute", "args": {"command": "echo side effect"}}


def knowledge_task_call(call_id: str = "call-1") -> dict[str, object]:
    return {
        "id": call_id,
        "name": "task",
        "args": {
            "description": "查阅文档证据",
            "subagent_type": "knowledge-researcher",
        },
    }


async def model_handler(call: dict[str, object]):
    return ModelResponse(result=[AIMessage(content="", tool_calls=[call])])


@pytest.mark.asyncio
async def test_baseline_allow_is_checkpointed_before_the_tool_gate() -> None:
    middleware = ApprovalPolicyMiddleware(registry_service=Registry())
    request = ModelRequest(
        state={
            "messages": [HumanMessage(content="write a file")],
            "effective_run_context": effective(),
        },
        runtime=Runtime(Store()),
        tools=[],
    )
    response = await middleware.awrap_model_call(
        request, lambda _: model_handler(write_call())
    )

    assert isinstance(response, ExtendedModelResponse)
    update = response.command.update
    assert update["permission_evaluations"][0]["route"] == "allow"
    assert len(update["execution_permits"]) == 1
    state = {**request.state, **update}
    called = 0

    async def handler(_request):
        nonlocal called
        called += 1
        return ToolMessage(content="done", tool_call_id="call-1", name="write_file")

    result = await middleware.awrap_tool_call(
        ToolRequest(state=state, runtime=request.runtime, tool_call=write_call()),
        handler,
    )
    assert result.content == "done"
    assert called == 1


@pytest.mark.asyncio
async def test_scoped_knowledge_task_receives_permit_and_reaches_child_handler() -> (
    None
):
    middleware = ApprovalPolicyMiddleware(registry_service=Registry())
    request = ModelRequest(
        state={
            "messages": [HumanMessage(content="find knowledge evidence")],
            "effective_run_context": effective(),
        },
        runtime=Runtime(Store()),
        tools=[],
    )
    call = knowledge_task_call()
    response = await middleware.awrap_model_call(request, lambda _: model_handler(call))
    assert isinstance(response, ExtendedModelResponse)
    assert response.command.update["permission_evaluations"][0]["route"] == "allow"
    assert response.command.update["pending_permission_actions"] == []
    state = {**request.state, **response.command.update}
    reached_child = 0

    async def handler(_request):
        nonlocal reached_child
        reached_child += 1
        return ToolMessage(content="evidence", tool_call_id="call-1", name="task")

    result = await middleware.awrap_tool_call(
        ToolRequest(state=state, runtime=request.runtime, tool_call=call), handler
    )
    assert result.content == "evidence"
    assert reached_child == 1


@pytest.mark.asyncio
async def test_human_once_and_thread_responses_use_only_server_held_pending_actions(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    middleware = ApprovalPolicyMiddleware(registry_service=Registry())
    request = ModelRequest(
        state={
            "messages": [HumanMessage(content="run command")],
            "effective_run_context": effective(),
        },
        runtime=Runtime(Store()),
        tools=[],
    )
    response = await middleware.awrap_model_call(
        request, lambda _: model_handler(execute_call())
    )
    pending_state = {**request.state, **response.command.update}
    monkeypatch.setattr(
        approval_module,
        "interrupt",
        lambda _payload: {
            "interrupt_id": "real-interrupt",
            "decisions": [{"tool_call_id": "call-1", "option_id": "thread"}],
        },
    )

    update = await middleware.aafter_model(pending_state, request.runtime)
    assert update is not None
    assert len(update["execution_permits"]) == 1
    assert len(update["thread_approval_grants"]) == 1
    assert update["pending_permission_actions"] == []


@pytest.mark.asyncio
async def test_pending_draft_is_sealed_before_official_interrupt_and_cleared_on_resume(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    events: list[str] = []
    reference = DraftReference(
        task_id=uuid4(),
        overlay_version=2,
        logical_run_id=uuid4(),
        interrupt_id="sealed-stage-1",
    )

    class Scope:
        async def seal_pending_draft(self, _interrupt_id: str) -> DraftReference:
            events.append("sealed")
            return reference

    middleware = ApprovalPolicyMiddleware(
        registry_service=Registry(), project_scope=Scope()
    )
    request = ModelRequest(
        state={"messages": [HumanMessage(content="run command")], "effective_run_context": effective()},
        runtime=Runtime(Store()),
        tools=[],
    )
    response = await middleware.awrap_model_call(
        request, lambda _: model_handler(execute_call())
    )
    assert response.command.update["workspace_draft"] == reference.storage_value()

    def interrupt(_payload: object) -> dict[str, object]:
        events.append("interrupt")
        return {
            "interrupt_id": "real-interrupt",
            "decisions": [{"tool_call_id": "call-1", "option_id": "once"}],
        }

    monkeypatch.setattr(approval_module, "interrupt", interrupt)
    resumed_update = await middleware.aafter_model(
        {**request.state, **response.command.update}, request.runtime
    )
    assert resumed_update is not None
    assert "workspace_draft" not in resumed_update
    assert events == ["sealed", "interrupt"]


@pytest.mark.asyncio
async def test_malformed_human_resume_preserves_the_pending_barrier(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    middleware = ApprovalPolicyMiddleware(registry_service=Registry())
    request = ModelRequest(
        state={
            "messages": [HumanMessage(content="run command")],
            "effective_run_context": effective(),
        },
        runtime=Runtime(Store()),
        tools=[],
    )
    response = await middleware.awrap_model_call(
        request, lambda _: model_handler(execute_call())
    )
    pending_state = {**request.state, **response.command.update}
    monkeypatch.setattr(
        approval_module, "interrupt", lambda _payload: {"decisions": []}
    )

    with pytest.raises(ValueError, match="PERMISSION_REVIEW_RESPONSE_INVALID"):
        await middleware.aafter_model(pending_state, request.runtime)

    assert (
        pending_state["pending_permission_actions"]
        == response.command.update["pending_permission_actions"]
    )


@pytest.mark.asyncio
async def test_failed_automatic_review_is_terminal_deny_not_a_human_fallback() -> None:
    middleware = ApprovalPolicyMiddleware(registry_service=Registry(), reviewer=None)
    request = ModelRequest(
        state={
            "messages": [HumanMessage(content="run command")],
            "effective_run_context": effective("auto_review"),
        },
        runtime=Runtime(Store()),
        tools=[],
    )
    response = await middleware.awrap_model_call(
        request, lambda _: model_handler(execute_call())
    )
    update = response.command.update
    assert update["permission_evaluations"][0]["route"] == "deny"
    assert (
        update["permission_evaluations"][0]["reasonCode"] == "AUTOMATIC_REVIEW_FAILED"
    )
    assert update["pending_permission_actions"] == []
    assert update["execution_permits"] == []


@pytest.mark.asyncio
async def test_full_access_online_side_effect_is_checkpointed_then_dispatched_once() -> (
    None
):
    middleware = ApprovalPolicyMiddleware(registry_service=Registry())
    request = ModelRequest(
        state={
            "messages": [HumanMessage(content="run command")],
            "effective_run_context": effective("full_access"),
        },
        runtime=Runtime(Store()),
        tools=[],
    )
    response = await middleware.awrap_model_call(
        request, lambda _: model_handler(execute_call())
    )
    state = {**request.state, **response.command.update}
    calls = 0

    async def handler(_request):
        nonlocal calls
        calls += 1
        return ToolMessage(content="done", tool_call_id="call-1", name="execute")

    result = await middleware.awrap_tool_call(
        ToolRequest(state=state, runtime=request.runtime, tool_call=execute_call()),
        handler,
    )

    assert response.command.update["permission_evaluations"][0]["route"] == "allow"
    assert len(response.command.update["execution_permits"]) == 1
    assert result.content == "done"
    assert calls == 1


def test_human_response_rejects_client_supplied_descriptors_or_incomplete_batches() -> (
    None
):
    middleware = ApprovalPolicyMiddleware(registry_service=Registry())
    pending = [{"toolCallId": "one"}, {"toolCallId": "two"}]
    with pytest.raises(ValueError):
        middleware._human_response(
            {
                "decisions": [
                    {"toolCallId": "one", "decision": "once", "hash": "forged"}
                ]
            },
            pending,
        )
    with pytest.raises(ValueError):
        middleware._human_response(
            {"decisions": [{"toolCallId": "one", "decision": "once"}]}, pending
        )


@pytest.mark.asyncio
@pytest.mark.parametrize("with_descriptor", [True, False])
async def test_mixed_batch_preserves_baseline_permit_and_once_needs_no_grant(
    monkeypatch: pytest.MonkeyPatch,
    with_descriptor: bool,
) -> None:
    middleware = ApprovalPolicyMiddleware(registry_service=Registry())
    runtime = Runtime(Store())
    request = ModelRequest(
        state={"effective_run_context": effective()}, runtime=runtime, tools=[]
    )
    calls = [write_call("baseline"), execute_call("human")]

    async def model(_request):
        return ModelResponse(result=[AIMessage(content="", tool_calls=calls)])

    response = await middleware.awrap_model_call(request, model)
    state = {**request.state, **response.command.update}
    if not with_descriptor:
        pending = state["pending_permission_actions"][0]
        pending["grantDescriptor"] = None
        pending["publicAction"]["grant_descriptor"] = None
        pending["publicAction"]["allowed_options"] = ["deny", "once"]
    monkeypatch.setattr(
        approval_module,
        "interrupt",
        lambda _payload: {
            "interrupt_id": "real-interrupt",
            "decisions": [
                {"tool_call_id": "human", "option_id": "once"},
            ],
        },
    )
    update = await middleware.aafter_model(state, runtime)
    assert len(update["execution_permits"]) == 2
    assert not update["thread_approval_grants"]
    dispatched = []

    async def handler(request):
        dispatched.append(request.tool_call["id"])
        return ToolMessage(content="done", tool_call_id=request.tool_call["id"])

    for call in calls:
        await middleware.awrap_tool_call(
            ToolRequest(state={**state, **update}, runtime=runtime, tool_call=call),
            handler,
        )
    assert dispatched == ["baseline", "human"]
