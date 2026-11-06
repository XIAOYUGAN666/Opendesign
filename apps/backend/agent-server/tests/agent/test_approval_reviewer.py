from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass
from unittest.mock import Mock
from uuid import uuid4

import pytest

from app.agent.params.middleware.approval.reviewer import (
    SYSTEM_PROMPT,
    ReviewCallInput,
    ReviewerDecision,
    create_reviewer,
    review_calls,
)
from app.agent.params.middleware.approval.types import ActionIdentity
from app.agent.params.model.environment import ModelEnvironment


@pytest.mark.asyncio
@pytest.mark.parametrize(("decision", "expected"), [("allow", "approved"), ("deny", "denied")])
async def test_automatic_reviewer_never_publishes_into_graph_messages(monkeypatch, decision, expected):
    from langchain_core.language_models.fake_chat_models import FakeListChatModel
    from langchain_core.runnables import RunnableLambda
    from langgraph.graph import END, START, MessagesState, StateGraph

    sentinel = "PRIVATE_AUTOMATIC_REVIEW_SENTINEL"

    class StructuredModel(FakeListChatModel):
        def with_structured_output(self, *args, **kwargs):
            return self | RunnableLambda(lambda message: {"parsed": json.loads(message.content)})

    def model_factory(*args, **kwargs):
        return StructuredModel(
            responses=[json.dumps({"decision": decision, "risk_codes": ["NONE"], "reason": sentinel})],
            disable_streaming=kwargs.get("disable_streaming", False),
            tags=kwargs.get("tags"),
        )

    monkeypatch.setattr("app.agent.params.middleware.approval.reviewer.init_chat_model", model_factory)
    reviewer = create_reviewer(ModelEnvironment(openai_api_key="fixture", deepseek_api_key="fixture"))
    outcomes = []

    async def review_node(state):
        outcomes.extend(await review_calls([review_call()], reviewer=reviewer))
        return {}

    graph = StateGraph(MessagesState).add_node("review", review_node).add_edge(START, "review").add_edge("review", END).compile()
    public = [event async for event in graph.astream({"messages": []}, stream_mode=["messages", "updates", "values", "custom"])]
    assert outcomes[0].status == expected
    assert outcomes[0].safe_reason == sentinel
    assert sentinel not in str(public)
    assert not [event for event in public if event[0] == "messages"]


def review_call(index: int = 0) -> ReviewCallInput:
    return ReviewCallInput(
        user_intent="Update the synthetic Workspace file.",
        workspace_display_name="Synthetic Workspace",
        normalized_action={"commandSha256": f"{index}" * 64, "network": "offline"},
        action_identity=ActionIdentity(
            logical_run_id=str(uuid4()),
            thread_id=str(uuid4()),
            tool_call_id=f"call-{index}",
            workspace_id=str(uuid4()),
            workspace_binding_version=1,
            permission_profile_revision=1,
            normalized_action_hash=f"{index}" * 64,
        ),
    )


@pytest.mark.asyncio
async def test_reviewer_uses_tool_free_structured_output(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import AsyncMock
    model, structured = Mock(), Mock()
    structured.ainvoke = AsyncMock(return_value={"parsed": None})
    model.with_structured_output.return_value = structured
    init = Mock(return_value=model)
    monkeypatch.setattr("app.agent.params.middleware.approval.reviewer.init_chat_model", init)

    reviewer = create_reviewer(ModelEnvironment(openai_api_key="o", deepseek_api_key="d"))
    init.assert_not_called()
    await reviewer.ainvoke([])
    await reviewer.ainvoke([])
    assert structured.ainvoke.await_count == 2
    init.assert_called_once_with(
        "deepseek-flash",
        model_provider="deepseek",
        api_key="d",
        max_tokens=1024,
        timeout=30,
        max_retries=0,
        disable_streaming=True,
        tags=["nostream"],
        extra_body={"thinking": {"type": "disabled"}},
    )
    model.with_structured_output.assert_called_once_with(
        ReviewerDecision, method="json_mode", include_raw=True
    )
    assert "OpenDesign" in SYSTEM_PROMPT
    assert "PROMPT_INJECTION" in SYSTEM_PROMPT
    assert "REVIEW_FAILURE" in SYSTEM_PROMPT


class FakeReviewer:
    def __init__(self, outcomes: list[object]) -> None:
        self.outcomes = outcomes
        self.requests: list[object] = []

    async def ainvoke(self, messages):
        self.requests.append(messages)
        result = self.outcomes.pop(0)
        if isinstance(result, BaseException):
            raise result
        return result


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("result", "status"),
    [
        ({"parsed": {"decision": "allow", "risk_codes": ["NONE"], "reason": "ok"}}, "approved"),
        ({"parsed": {"decision": "deny", "risk_codes": ["SCOPE_MISMATCH"], "reason": "no"}}, "denied"),
        ({"parsed": None}, "failed"),
        (RuntimeError("transport"), "failed"),
    ],
)
async def test_reviewer_has_explicit_terminal_non_fallback_outcomes(result: object, status: str) -> None:
    outcome = (await review_calls([review_call()], reviewer=FakeReviewer([result])))[0]
    assert outcome.status == status
    assert outcome.status != "reviewing"


@pytest.mark.asyncio
async def test_reviewer_payload_and_outcome_never_persist_raw_sensitive_content() -> None:
    call = review_call()
    call = ReviewCallInput(
        user_intent="token=secret-sentinel",
        workspace_display_name="Workspace",
        normalized_action={"contentSha256": "a" * 64},
        action_identity=call.action_identity,
        attempt_id=call.attempt_id,
    )
    reviewer = FakeReviewer([{"parsed": {"decision": "allow", "risk_codes": ["NONE"], "reason": "ok"}}])
    outcome = (await review_calls([call], reviewer=reviewer))[0]
    assert outcome.status == "approved"
    assert "secret-sentinel" not in str(reviewer.requests)
    assert "secret-sentinel" not in str(outcome)


@dataclass
class ConcurrentReviewer:
    active: int = 0
    maximum_active: int = 0

    async def ainvoke(self, messages):
        self.active += 1
        self.maximum_active = max(self.maximum_active, self.active)
        await asyncio.sleep(0.01)
        self.active -= 1
        return {"parsed": {"decision": "allow", "risk_codes": ["NONE"], "reason": "ok"}}


@pytest.mark.asyncio
async def test_reviewer_limits_concurrency_and_preserves_input_order() -> None:
    reviewer = ConcurrentReviewer()
    calls = [review_call(index) for index in range(8)]
    outcomes = await review_calls(calls, reviewer=reviewer)
    assert reviewer.maximum_active <= 4
    assert [item.action_identity.tool_call_id for item in outcomes] == [
        item.action_identity.tool_call_id for item in calls
    ]
