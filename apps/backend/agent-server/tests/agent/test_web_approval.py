from __future__ import annotations

import json
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest
from langchain.agents.middleware import ModelResponse
from langchain_core.messages import AIMessage, HumanMessage
from pydantic import SecretStr

from app.agent.params.middleware.approval.grants import ExactActionGrantDescriptor, issue_exact_action_grant
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.params.middleware.approval.policy import PermissionPolicy
from app.agent.params.middleware.approval.presentation import safe_display_for
from app.agent.params.middleware.approval.types import ActionNormalizationError
from app.agent.params.tools.environment import ToolEnvironment
from app.agent.run_context import EffectiveRunContext


def effective(profile="ask_user", *, enabled=True):
    return EffectiveRunContext(
        web_access_enabled=enabled, thread_id=uuid4(), logical_run_id=uuid4(),
        workspace_id=uuid4(), workspace_binding_version=1,
        permission_profile=profile, permission_profile_revision=1,
        sandbox_network_mode="online" if profile == "full_access" else "offline",
        reviewer_route={"ask_user": "human", "auto_review": "automatic", "full_access": "none"}[profile],
    )


def call(name="web_search", args=None, call_id="web-1"):
    return {"id": call_id, "name": name, "args": args if args is not None else {"query": "LangGraph 官方 interrupt API"}}


def configured():
    return ToolEnvironment(deepseek_search_api_key=SecretStr("synthetic-test-key"))


async def evaluate(middleware, tool_call, context=None):
    context = context or effective()
    request = SimpleNamespace(
        state={"effective_run_context": context.storage_value(), "messages": [HumanMessage(content="查找官方文档")]},
        runtime=SimpleNamespace(store=None), tools=[],
    )
    async def handler(_request):
        return ModelResponse(result=[AIMessage(content="", tool_calls=[tool_call])])
    response = await middleware.awrap_model_call(request, handler)
    return {**request.state, **response.command.update}


@pytest.mark.parametrize("tool_call", [call(), call("web_fetch", {"url": "https://docs.langchain.com/oss/python/langgraph/interrupts"})])
def test_web_mode_matrix(tool_call):
    action = ActionNormalizer().normalize(tool_call)
    routes = {}
    disabled = {}
    for profile in ("ask_user", "auto_review", "full_access"):
        routes[profile] = PermissionPolicy().evaluate(profile=profile, action=action, effective=effective(profile), matching_grant=None).route
        disabled[profile] = PermissionPolicy().evaluate(profile=profile, action=action, effective=effective(profile, enabled=False), matching_grant=None).route
    assert routes == {"ask_user": "human", "auto_review": "review", "full_access": "allow"}
    assert disabled == {"ask_user": "deny", "auto_review": "deny", "full_access": "deny"}


def test_web_read_is_not_baseline_allowed():
    action = ActionNormalizer().normalize(call())
    decision = PermissionPolicy().evaluate(profile="ask_user", action=action, effective=effective(), matching_grant=None)
    assert action.kind == "web_read" and action.risk == "read_only"
    assert decision.route == "human" and decision.reason_code != "BASELINE_ACTION_ALLOWED"


def test_web_canonical_defaults_and_all_parameters_are_bound():
    normalize = ActionNormalizer().normalize
    assert normalize(call()).normalized_action_hash == normalize(call(args={**call()["args"], "count": 5})).normalized_action_hash
    base = normalize(call("web_fetch", {"url": "https://example.com/docs"}))
    assert base.normalized_payload == {"provider": "deepseek", "operation": "fetch", "url": "https://example.com/docs", "start_char": 0, "max_chars": 20000}
    for args in ({"url": "https://example.org/docs"}, {"url": "https://example.com/docs", "start_char": 1}, {"url": "https://example.com/docs", "max_chars": 1}):
        assert normalize(call("web_fetch", args)).normalized_action_hash != base.normalized_action_hash
    for args in ({"query": "x", "count": True}, {"query": "x", "count": "5"}, {"query": "x", "extra": "x"}):
        with pytest.raises(ActionNormalizationError):
            normalize(call(args=args))


@pytest.mark.parametrize("value", ["sk-private-synthetic", "token=private-synthetic", "C:\\Users\\private\\report.docx", "/workspace/private.txt", "/home/user/private.txt", "file:///etc/private", "Bearer private-synthetic", "hello\x1bworld"])
def test_web_unsafe_arguments_are_hard_denied(value):
    try:
        action = ActionNormalizer().normalize(call(args={"query": value}))
    except ActionNormalizationError:
        return
    assert safe_display_for(tool_call=call(args={"query": value}), action=action) is None
    for profile in ("ask_user", "auto_review", "full_access"):
        assert PermissionPolicy().evaluate(profile=profile, action=action, effective=effective(profile), matching_grant=None).route == "deny"


def test_web_display_contains_safe_semantics_and_deepseek_range():
    for tool_call, title, text in [(call(), "联网搜索", "LangGraph"), (call("web_fetch", {"url": "https://docs.langchain.com/path", "start_char": 50, "max_chars": 100}), "读取网页", "50")]:
        action = ActionNormalizer().normalize(tool_call)
        display = safe_display_for(tool_call=tool_call, action=action)
        assert display.title == title and "DeepSeek" in display.summary
        assert text in display.detail and len(display.detail) <= 512


def test_web_exact_grants_do_not_expand_or_override_disabled():
    context = effective()
    action = ActionNormalizer().normalize(call())
    grant = issue_exact_action_grant(source_interrupt_id="i", action=action, effective=context, descriptor=ExactActionGrantDescriptor(normalized_action_hash=action.normalized_action_hash))
    def route(ctx=context, act=action, item=grant):
        return PermissionPolicy().evaluate(profile="ask_user", action=act, effective=ctx, matching_grant=item).route
    assert route() == "allow"
    assert route(ctx=context.model_copy(update={"web_access_enabled": False})) == "deny"
    assert route(ctx=context.model_copy(update={"thread_id": uuid4()})) == "human"
    assert route(item=replace(grant, permission_profile_revision=2)) == "human"
    assert route(act=ActionNormalizer().normalize(call(args={"query": "other"}))) == "human"


@pytest.mark.asyncio
@pytest.mark.parametrize("profile", ["ask_user", "auto_review", "full_access"])
async def test_web_missing_key_has_no_approval_or_permit(profile):
    middleware = ApprovalPolicyMiddleware(tool_environment=ToolEnvironment())
    state = await evaluate(middleware, call(), effective(profile))
    assert state["pending_permission_actions"] == state["execution_permits"] == []
    assert state["permission_evaluations"][0]["reasonCode"] == "not_configured"


@pytest.mark.asyncio
async def test_web_reviewer_gets_safe_semantics_and_bound_hash_without_human_fallback():
    seen = []
    class Reviewer:
        async def ainvoke(self, messages):
            seen.extend(messages)
            return {"parsed": {"decision": "deny", "risk_codes": ["SCOPE_MISMATCH"], "reason": "Denied"}}
    state = await evaluate(ApprovalPolicyMiddleware(tool_environment=configured(), reviewer=Reviewer()), call(), effective("auto_review"))
    action = json.loads(seen[1].content)["action"]
    assert "LangGraph" in json.dumps(action, ensure_ascii=False)
    assert action["normalizedActionHash"] == state["permission_evaluations"][0]["action"]["normalizedActionHash"]
    assert "DeepSeek" in json.dumps(action)
    assert state["execution_permits"] == state["pending_permission_actions"] == []


@pytest.mark.asyncio
@pytest.mark.parametrize("failure,expected", [(TimeoutError, "timed_out"), (RuntimeError, "failed")])
async def test_web_auto_failure_never_falls_back_to_human(failure, expected):
    class Reviewer:
        async def ainvoke(self, messages):
            raise failure("synthetic reviewer failure")
    state = await evaluate(ApprovalPolicyMiddleware(tool_environment=configured(), reviewer=Reviewer()), call(), effective("auto_review"))
    assert state["execution_permits"] == state["pending_permission_actions"] == []
    assert state["review_attempts"][0]["status"] == expected


@pytest.mark.parametrize("change", [{"url": "https://example.org/doc"}, {"url": "https://example.com/doc", "start_char": 1}, {"url": "https://example.com/doc", "max_chars": 10}])
def test_web_fetch_grant_never_covers_another_target_or_range(change):
    context = effective()
    action = ActionNormalizer().normalize(call("web_fetch", {"url": "https://example.com/doc"}))
    grant = issue_exact_action_grant(source_interrupt_id="i", action=action, effective=context, descriptor=ExactActionGrantDescriptor(normalized_action_hash=action.normalized_action_hash))
    changed = ActionNormalizer().normalize(call("web_fetch", change))
    assert PermissionPolicy().evaluate(profile="ask_user", action=changed, effective=context, matching_grant=grant).route == "human"
