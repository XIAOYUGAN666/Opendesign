from __future__ import annotations

import asyncio
from contextvars import copy_context
from contextvars import Context
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4
from typing import Annotated

import pytest
from langchain_core.messages import ToolMessage
from langchain_core.runnables import RunnableConfig
from langchain_core.tools import InjectedToolCallId, tool

from app.agent.params.middleware.approval.gate import ExecutionAttemptRepository, ExecutionGate, ExecutionGateError, ExecutionPermit
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.types import ActionIdentity
from app.agent.params.tools.client import WebToolError
from app.agent.params.tools.schemas import WebFetchInput, WebSearchInput
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from tests.agent.test_web_approval import call, configured, effective, evaluate


class Store:
    def __init__(self, *, fail_put=False):
        self.values = {}
        self.fail_put = fail_put
    async def aget(self, namespace, key):
        value = self.values.get((namespace, key))
        return None if value is None else SimpleNamespace(value=value)
    async def aput(self, namespace, key, value, **kwargs):
        if self.fail_put:
            raise OSError("synthetic unavailable")
        self.values[namespace, key] = value


def action_identity(args=None):
    action = ActionNormalizer().normalize({"name": "web_search", "args": args or {"query": "official docs"}})
    identity = ActionIdentity(logical_run_id=str(uuid4()), thread_id=str(uuid4()), tool_call_id="web-1", workspace_id=str(uuid4()), workspace_binding_version=1, permission_profile_revision=1, normalized_action_hash=action.normalized_action_hash)
    return action, identity


@pytest.mark.asyncio
async def test_web_claim_precedes_http():
    action, identity = action_identity()
    store = Store()
    calls = 0
    async def http():
        nonlocal calls
        assert len(store.values) == 1
        assert next(iter(store.values.values()))["state"] == "claimed"
        calls += 1
        return ToolMessage(content="done", tool_call_id="web-1")
    gate = ExecutionGate(ExecutionAttemptRepository(store))
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    assert calls == 0
    await gate.dispatch(action=action, identity=identity, permit=permit, handler=http)
    with pytest.raises(ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"):
        await gate.dispatch(action=action, identity=identity, permit=permit, handler=http)
    assert calls == 1


@pytest.mark.asyncio
async def test_web_direct_invocation_has_no_dispatch_proof():
    from app.agent.params.middleware.approval.web_dispatch import consume_web_dispatch
    with pytest.raises(RuntimeError):
        consume_web_dispatch("web_search", {"query": "official docs"})


@pytest.mark.asyncio
async def test_web_replay_or_changed_args_never_dispatch():
    from app.agent.params.middleware.approval.web_dispatch import bind_web_dispatch, consume_web_dispatch
    action, identity = action_identity()
    with bind_web_dispatch(action, identity, enabled=True):
        with pytest.raises(RuntimeError):
            consume_web_dispatch("web_search", {"query": "changed"})
        consume_web_dispatch("web_search", {"query": "official docs", "count": 5})
        with pytest.raises(RuntimeError):
            consume_web_dispatch("web_search", {"query": "official docs"})
    with pytest.raises(RuntimeError):
        consume_web_dispatch("web_search", {"query": "official docs"})
    with pytest.raises(RuntimeError):
        with bind_web_dispatch(action, replace(identity, normalized_action_hash="0" * 64), enabled=True):
            pytest.fail("invalid identity must never bind")


@pytest.mark.asyncio
async def test_web_child_context_cannot_borrow_parent_proof():
    from app.agent.params.middleware.approval.web_dispatch import bind_web_dispatch, consume_web_dispatch
    action, identity = action_identity()
    async def child():
        with pytest.raises(RuntimeError):
            consume_web_dispatch("web_search", {"query": "official docs"})
    with bind_web_dispatch(action, identity, enabled=True):
        await asyncio.create_task(child())
        consume_web_dispatch("web_search", {"query": "official docs"})


@pytest.mark.asyncio
@pytest.mark.parametrize("outcome,state", [("known", "completed"), ("unknown", "unknown")])
async def test_web_error_preserves_category_and_dispatch_fact(outcome, state):
    action, identity = action_identity()
    store = Store()
    gate = ExecutionGate(ExecutionAttemptRepository(store))
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    async def http():
        raise WebToolError("timeout", outcome)
    with pytest.raises(WebToolError) as error:
        await gate.dispatch(action=action, identity=identity, permit=permit, handler=http)
    assert error.value.category == "timeout" and error.value.outcome == outcome
    assert next(iter(store.values.values()))["state"] == state
    with pytest.raises(ExecutionGateError):
        await gate.dispatch(action=action, identity=identity, permit=permit, handler=http)


@pytest.mark.asyncio
async def test_web_cancellation_propagates_and_marks_unknown():
    action, identity = action_identity()
    store = Store()
    async def cancelled():
        raise asyncio.CancelledError
    with pytest.raises(asyncio.CancelledError):
        await ExecutionGate(ExecutionAttemptRepository(store)).dispatch(action=action, identity=identity, permit=ExecutionPermit.issue(permit_id=uuid4(), identity=identity), handler=cancelled)
    assert next(iter(store.values.values()))["state"] == "unknown"


def guarded_tool(provider):
    from app.agent.params.middleware.approval.web_dispatch import consume_web_dispatch, guard_web_dispatch_tool
    @tool("web_search", args_schema=WebSearchInput, response_format="content_and_artifact")
    async def search(query: str, tool_call_id: Annotated[str, InjectedToolCallId], count: int = 5):
        """Synthetic official web tool; no HTTP transport."""
        consume_web_dispatch("web_search", {"query": query, "count": count})
        return await provider()
    return guard_web_dispatch_tool(search)


@pytest.mark.asyncio
async def test_web_official_ainvoke_handoff_after_claim_and_concurrent_context_isolation():
    from app.agent.params.middleware.approval.web_dispatch import bind_web_dispatch, consume_web_dispatch
    action, identity = action_identity()
    store = Store()
    calls = 0
    async def provider():
        nonlocal calls
        assert next(iter(store.values.values()))["state"] == "claimed"
        calls += 1
        async def copied_child():
            with pytest.raises(RuntimeError):
                consume_web_dispatch("web_search", {"query": "official docs"})
        await asyncio.create_task(copied_child(), context=copy_context())
        return "done", {"synthetic": True}
    search = guarded_tool(provider)
    tool_call = {"name": "web_search", "id": "web-1", "type": "tool_call", "args": {"query": "official docs"}}
    async def sibling():
        with pytest.raises(RuntimeError):
            await search.ainvoke(tool_call)
        with pytest.raises(RuntimeError):
            consume_web_dispatch("web_search", tool_call["args"])
    async def admitted():
        with bind_web_dispatch(action, identity, enabled=True):
            await asyncio.create_task(sibling(), context=copy_context())
            output = await search.ainvoke(tool_call)
            await asyncio.create_task(sibling(), context=copy_context())
            return output
    gate = ExecutionGate(ExecutionAttemptRepository(store))
    output = await gate.dispatch(action=action, identity=identity, permit=ExecutionPermit.issue(permit_id=uuid4(), identity=identity), handler=admitted)
    assert output.content == "done" and output.artifact == {"synthetic": True}
    assert calls == 1
    with pytest.raises(RuntimeError):
        await search.ainvoke(tool_call)


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ["call_id", "name", "envelope_name", "args", "injected_arg"])
async def test_web_official_invocation_rejects_different_call_or_args(change):
    from app.agent.params.middleware.approval.web_dispatch import bind_web_dispatch
    action, identity = action_identity()
    calls = 0
    async def provider():
        nonlocal calls
        calls += 1
        return "done", {}
    search = guarded_tool(provider)
    tool_call = {"name": "web_search", "id": "web-1", "type": "tool_call", "args": {"query": "official docs"}}
    if change == "call_id":
        tool_call["id"] = "other-call"
    elif change == "name":
        search.name = "web_fetch"
    elif change == "envelope_name":
        tool_call["name"] = "web_fetch"
    elif change == "args":
        tool_call["args"] = {"query": "other docs"}
    else:
        tool_call["args"]["tool_call_id"] = "web-1"
    with bind_web_dispatch(action, identity, enabled=True):
        with pytest.raises((RuntimeError, ValueError)):
            await search.ainvoke(tool_call)
    assert calls == 0


@pytest.mark.asyncio
async def test_web_reserved_coroutine_abandonment_reuse_and_post_reservation_sibling():
    from app.agent.params.middleware.approval.web_dispatch import bind_web_dispatch, consume_web_dispatch
    action, identity = action_identity()
    calls = 0
    async def provider():
        nonlocal calls
        calls += 1
        return "done", {}
    search = guarded_tool(provider)
    with bind_web_dispatch(action, identity, enabled=True):
        pending = search._arun(query="official docs", count=5, tool_call_id="web-1", config={})
        with pytest.raises(RuntimeError):
            search._arun(query="official docs", count=5, tool_call_id="web-1", config={})
        async def sibling():
            with pytest.raises(RuntimeError):
                consume_web_dispatch("web_search", {"query": "official docs"})
            with pytest.raises(RuntimeError):
                await search.ainvoke({"name": "web_search", "id": "web-1", "type": "tool_call", "args": {"query": "official docs"}})
        await asyncio.create_task(sibling(), context=copy_context())
    with pytest.raises(RuntimeError):
        await pending
    with pytest.raises(RuntimeError):
        await pending
    assert calls == 0


@pytest.mark.asyncio
@pytest.mark.parametrize("error", [WebToolError("rate_limited", "known"), asyncio.CancelledError()])
async def test_web_official_error_and_cancel_clear_handoff(error):
    from app.agent.params.middleware.approval.web_dispatch import bind_web_dispatch, consume_web_dispatch
    action, identity = action_identity()
    async def provider():
        raise error
    search = guarded_tool(provider)
    with bind_web_dispatch(action, identity, enabled=True):
        with pytest.raises(type(error)):
            await search.ainvoke({"name": "web_search", "id": "web-1", "type": "tool_call", "args": {"query": "official docs"}})
        with pytest.raises(RuntimeError):
            consume_web_dispatch("web_search", {"query": "official docs"})
    with pytest.raises(RuntimeError):
        consume_web_dispatch("web_search", {"query": "official docs"})


@pytest.mark.asyncio
async def test_web_existing_hitl_gate_and_official_tool_approve_exactly_once(monkeypatch):
    import langchain.agents.middleware.human_in_the_loop as official_hitl
    from langchain_core.messages import AIMessage
    from langgraph.runtime import Runtime
    store = Store()
    calls = 0
    async def provider():
        nonlocal calls
        assert next(iter(store.values.values()))["state"] == "claimed"
        calls += 1
        return "done", {}
    search = guarded_tool(provider)
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    tool_call = call(args={"query": "official docs"})
    state = await evaluate(middleware, tool_call)
    state["messages"].append(AIMessage(content="", tool_calls=[tool_call]))
    request = SimpleNamespace(state=state, tool_call=tool_call, runtime=SimpleNamespace(store=store))
    async def handler(req):
        return await search.ainvoke({**req.tool_call, "type": "tool_call"})
    blocked = await middleware.awrap_tool_call(request, handler)
    assert blocked.status == "error" and calls == 0 and not store.values
    seen = []
    def approve(payload):
        seen.append(payload)
        return {"decisions": [{"type": "approve"}]}
    monkeypatch.setattr(official_hitl, "interrupt", approve)
    update = await middleware.aafter_model(state, Runtime())
    assert seen[0]["review_configs"][0]["allowed_decisions"] == ["approve", "reject"]
    public = seen[0]["action_requests"][0]["args"]
    assert public["display"]["title"] == "联网搜索" and "official docs" in public["display"]["detail"]
    assert "query" not in public
    state.update(update)
    assert (await middleware.awrap_tool_call(request, handler)).content == "done"
    replay = await middleware.awrap_tool_call(request, handler)
    assert replay.status == "error" and replay.content == "EXECUTION_RESULT_UNKNOWN" and calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("fault", ["missing_key", "claim_failure", "lost_proof", "disabled", "thread", "logical_run", "workspace", "binding", "revision", "call_id", "query"])
async def test_web_preflight_and_permit_failures_have_zero_provider_calls(fault):
    from app.agent.params.tools.environment import ToolEnvironment
    tool_call = call(args={"query": "official docs"})
    context = effective("full_access")
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    state = await evaluate(middleware, tool_call, context)
    store = Store(fail_put=fault == "claim_failure")
    calls = 0
    async def provider():
        nonlocal calls
        calls += 1
        return "done", {}
    search = guarded_tool(provider)
    if fault == "missing_key":
        middleware.tool_environment = ToolEnvironment()
    elif fault == "disabled":
        state["effective_run_context"]["webAccessEnabled"] = False
    elif fault in {"thread", "logical_run", "workspace"}:
        state["effective_run_context"][{"thread": "threadId", "logical_run": "logicalRunId", "workspace": "workspaceId"}[fault]] = str(uuid4())
    elif fault in {"binding", "revision"}:
        state["effective_run_context"]["workspaceBindingVersion" if fault == "binding" else "permissionProfileRevision"] = 2
    elif fault == "call_id":
        tool_call = {**tool_call, "id": "other-call"}
    elif fault == "query":
        tool_call = call(args={"query": "other docs"})
    async def handler(request):
        invocation = search.ainvoke({**request.tool_call, "type": "tool_call"})
        if fault == "lost_proof":
            return await asyncio.create_task(invocation, context=Context())
        return await invocation
    request = SimpleNamespace(state=state, tool_call=tool_call, runtime=SimpleNamespace(store=store))
    result = await middleware.awrap_tool_call(request, handler)
    assert result.status == "error" and calls == 0
    if fault != "lost_proof":
        assert not store.values


@pytest.mark.asyncio
async def test_web_middleware_preserves_unknown_category_and_claim():
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    tool_call = call(args={"query": "official docs"})
    state = await evaluate(middleware, tool_call, effective("full_access"))
    store = Store()
    async def provider():
        raise WebToolError("timeout", "unknown")
    search = guarded_tool(provider)
    async def handler(request):
        return await search.ainvoke({**request.tool_call, "type": "tool_call"})
    request = SimpleNamespace(state=state, tool_call=tool_call, runtime=SimpleNamespace(store=store))
    result = await middleware.awrap_tool_call(request, handler)
    assert result.status == "error" and "timeout" in result.content and "EXECUTION_RESULT_UNKNOWN" in result.content
    assert next(iter(store.values.values()))["state"] == "unknown"


@pytest.mark.asyncio
@pytest.mark.parametrize("change", [None, "url", "start_char", "max_chars"])
async def test_web_fetch_official_tool_is_bound_to_target_and_range(change):
    from app.agent.params.middleware.approval.web_dispatch import consume_web_dispatch, guard_web_dispatch_tool
    calls = 0
    @tool("web_fetch", args_schema=WebFetchInput, response_format="content_and_artifact")
    async def fetch(url: str, tool_call_id: Annotated[str, InjectedToolCallId], start_char: int = 0, max_chars: int = 20000):
        """Synthetic official fetch; never accesses network."""
        nonlocal calls
        consume_web_dispatch("web_fetch", {"url": url, "start_char": start_char, "max_chars": max_chars})
        calls += 1
        return "original markdown", {"synthetic": True}
    guarded = guard_web_dispatch_tool(fetch)
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    tool_call = call("web_fetch", {"url": "https://example.com/doc", "start_char": 5, "max_chars": 20})
    state = await evaluate(middleware, tool_call, effective("full_access"))
    if change:
        tool_call["args"][change] = "https://example.org/doc" if change == "url" else 10
    store = Store()
    async def handler(request):
        return await guarded.ainvoke({**request.tool_call, "type": "tool_call"})
    result = await middleware.awrap_tool_call(SimpleNamespace(state=state, tool_call=tool_call, runtime=SimpleNamespace(store=store)), handler)
    assert calls == (0 if change else 1)
    assert result.status == ("error" if change else "success")
    if change:
        assert not store.values


@pytest.mark.asyncio
async def test_web_known_error_completion_failure_retains_category_and_unknown_fact():
    action, identity = action_identity()
    class CompletionFails(Store):
        async def aput(self, namespace, key, value, **kwargs):
            if self.values:
                raise OSError("synthetic completion write failure")
            await super().aput(namespace, key, value, **kwargs)
    store = CompletionFails()
    calls = 0
    async def provider():
        nonlocal calls
        calls += 1
        raise WebToolError("rate_limited", "known")
    gate = ExecutionGate(ExecutionAttemptRepository(store))
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    with pytest.raises(WebToolError) as error:
        await gate.dispatch(action=action, identity=identity, permit=permit, handler=provider)
    assert error.value.category == "rate_limited" and error.value.outcome == "unknown"
    assert next(iter(store.values.values()))["state"] == "claimed"
    with pytest.raises(ExecutionGateError):
        await gate.dispatch(action=action, identity=identity, permit=permit, handler=provider)
    assert calls == 1


@pytest.mark.asyncio
async def test_web_running_invocation_cancellation_stays_cancelled_and_cannot_replay():
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    tool_call = call(args={"query": "official docs"})
    state = await evaluate(middleware, tool_call, effective("full_access"))
    store = Store()
    dispatched = asyncio.Event()
    calls = 0
    async def provider():
        nonlocal calls
        calls += 1
        dispatched.set()
        await asyncio.Event().wait()
    search = guarded_tool(provider)
    async def handler(request):
        return await search.ainvoke({**request.tool_call, "type": "tool_call"})
    request = SimpleNamespace(state=state, tool_call=tool_call, runtime=SimpleNamespace(store=store))
    invocation = asyncio.create_task(middleware.awrap_tool_call(request, handler))
    await asyncio.wait_for(dispatched.wait(), timeout=2)
    invocation.cancel()
    with pytest.raises(asyncio.CancelledError):
        await invocation
    assert next(iter(store.values.values()))["state"] == "unknown"
    replay = await middleware.awrap_tool_call(request, handler)
    assert replay.status == "error" and calls == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("same_identity", [True, False])
async def test_web_concurrent_dispatches_keep_proofs_and_claims_isolated(same_identity):
    middleware = ApprovalPolicyMiddleware(tool_environment=configured())
    context = effective("full_access")
    first = call(args={"query": "official docs"})
    second = first if same_identity else call(args={"query": "official docs"}, call_id="web-2")
    first_state = await evaluate(middleware, first, context)
    second_state = first_state if same_identity else await evaluate(middleware, second, context)
    store = Store()
    calls = 0
    async def provider():
        nonlocal calls
        calls += 1
        await asyncio.sleep(0)
        return "done", {}
    search = guarded_tool(provider)
    async def handler(request):
        return await search.ainvoke({**request.tool_call, "type": "tool_call"})
    requests = [SimpleNamespace(state=state, tool_call=tool_call, runtime=SimpleNamespace(store=store)) for state, tool_call in ((first_state, first), (second_state, second))]
    results = await asyncio.gather(*(middleware.awrap_tool_call(request, handler) for request in requests))
    assert calls == (1 if same_identity else 2)
    assert sum(result.status == "success" for result in results) == calls


@pytest.mark.asyncio
async def test_web_guard_preserves_official_config_callbacks_schema_and_artifact():
    from app.agent.params.middleware.approval.web_dispatch import bind_web_dispatch, consume_web_dispatch, guard_web_dispatch_tool
    seen = []
    @tool("web_search", args_schema=WebSearchInput, response_format="content_and_artifact")
    async def search(query: str, tool_call_id: Annotated[str, InjectedToolCallId], config: RunnableConfig, count: int = 5, callbacks=None):
        """Test public injected config/callback seams."""
        consume_web_dispatch("web_search", {"query": query, "count": count})
        seen.append((tool_call_id, config["metadata"]["synthetic"], callbacks is not None))
        return "done", {"synthetic": True}
    search.metadata = {"source": "synthetic"}
    guarded = guard_web_dispatch_tool(search)
    assert guarded.args_schema is search.args_schema
    assert guarded.coroutine is search.coroutine
    assert guarded.metadata == search.metadata
    action, identity = action_identity()
    with bind_web_dispatch(action, identity, enabled=True):
        result = await guarded.ainvoke({"name": "web_search", "id": "web-1", "type": "tool_call", "args": {"query": "official docs"}}, config={"metadata": {"synthetic": "kept"}})
    assert seen == [("web-1", "kept", True)]
    assert result.artifact == {"synthetic": True}


@pytest.mark.asyncio
@pytest.mark.parametrize("provider_result", ["success", "tool_error", "known_error"])
async def test_web_cancellation_during_completion_persistence_marks_unknown(provider_result):
    action, identity = action_identity()
    completion_entered = asyncio.Event()

    class CompletionBarrierStore(Store):
        async def aput(self, namespace, key, value, **kwargs):
            if value["state"] == "completed":
                completion_entered.set()
                await asyncio.Event().wait()
            await super().aput(namespace, key, value, **kwargs)

    store = CompletionBarrierStore()
    gate = ExecutionGate(ExecutionAttemptRepository(store))
    permit = ExecutionPermit.issue(permit_id=uuid4(), identity=identity)
    calls = 0

    async def provider():
        nonlocal calls
        calls += 1
        if provider_result == "known_error":
            raise WebToolError("rate_limited", "known")
        return ToolMessage(
            content="done", tool_call_id="web-1",
            status="error" if provider_result == "tool_error" else "success",
        )

    invocation = asyncio.create_task(gate.dispatch(
        action=action, identity=identity, permit=permit, handler=provider,
    ))
    try:
        await asyncio.wait_for(completion_entered.wait(), timeout=2)
        invocation.cancel()
        with pytest.raises(asyncio.CancelledError):
            await invocation
    finally:
        if not invocation.done():
            invocation.cancel()
            with pytest.raises(asyncio.CancelledError):
                await invocation

    assert calls == 1
    assert next(iter(store.values.values()))["state"] == "unknown"
    assert gate.audit.events[-1]["status"] == "unknown"
    assert gate.audit.events[-1]["reasonCode"] == "CANCELLED"
    with pytest.raises(ExecutionGateError, match="EXECUTION_RESULT_UNKNOWN"):
        await gate.dispatch(action=action, identity=identity, permit=permit, handler=provider)
    assert calls == 1
