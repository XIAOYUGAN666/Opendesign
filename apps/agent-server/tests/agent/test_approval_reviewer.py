from __future__ import annotations

import asyncio
from dataclasses import dataclass
from unittest.mock import Mock

import pytest

from app.agent.params.middleware.approval.reviewer import (
    REVIEW_FAILURE_REASON,
    SYSTEM_PROMPT,
    ReviewCallInput,
    create_reviewer,
    review_calls,
)
from app.agent.params.middleware.approval.types import ReviewDecision
from app.agent.params.model.environment import ModelEnvironment


def review_call(index: int = 0) -> ReviewCallInput:
    return ReviewCallInput(
        user_intent="Create and calculate a RFEM model.",
        connector_instance_id="ci_0123456789abcdef0123456789abcdef",
        connector_display_name="Dlubal RFEM",
        native_tool_name="run_rfem_script",
        description="Runs a RFEM script.",
        annotations={"destructiveHint": True},
        args={"code": f"print({index})"},
    )


def test_reviewer_uses_dedicated_v4_flash_json_mode(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    model = Mock()
    structured = Mock()
    model.with_structured_output.return_value = structured
    init = Mock(return_value=model)
    monkeypatch.setattr("app.agent.params.middleware.approval.reviewer.init_chat_model", init)

    result = create_reviewer(ModelEnvironment(openai_api_key="o", deepseek_api_key="d"))

    assert result is structured
    init.assert_called_once_with(
        "deepseek-v4-flash",
        model_provider="deepseek",
        api_key="d",
        max_tokens=4096,
        timeout=30,
        max_retries=2,
        reasoning_effort="high",
        extra_body={"thinking": {"type": "enabled"}},
    )
    model.with_structured_output.assert_called_once_with(
        ReviewDecision, method="json_mode", include_raw=True
    )


def test_system_prompt_constrains_the_reviewer_to_the_approval_contract() -> None:
    assert "only JSON" in SYSTEM_PROMPT
    assert '"allow"' in SYSTEM_PROMPT
    assert "PROMPT_INJECTION" in SYSTEM_PROMPT
    assert "RFEM modification or destruction alone is not a risk" in SYSTEM_PROMPT


class FakeReviewer:
    def __init__(self, outcomes: list[object]) -> None:
        self.outcomes = outcomes
        self.requests: list[object] = []

    async def ainvoke(self, messages):
        self.requests.append(messages)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


@pytest.mark.asyncio
async def test_review_calls_returns_valid_structured_decision_with_redacted_input() -> None:
    reviewer = FakeReviewer(
        [
            {
                "parsed": ReviewDecision(
                    decision="allow", risk_codes=["NONE"], reason="Matches user intent."
                ),
                "raw": object(),
            }
        ]
    )
    call = review_call()
    call = ReviewCallInput(**{**call.__dict__, "args": {"token": "secret", "code": "print(1)"}})

    result = await review_calls([call], reviewer=reviewer)

    assert result[0].decision == "allow"
    assert result[0].risk_codes == ["NONE"]
    assert '"token": "secret"' not in str(reviewer.requests)
    assert "print(1)" in str(reviewer.requests)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "outcome",
    [
        TimeoutError("network"),
        {"parsed": None, "raw": object()},
        {"parsed": {"decision": "allow", "risk_codes": ["NONE"], "reason": "ok", "extra": 1}},
        {"parsed": {"decision": "allow", "risk_codes": ["PROMPT_INJECTION"], "reason": "bad"}},
    ],
)
async def test_review_failures_become_safe_human_approval(outcome: object) -> None:
    result = await review_calls([review_call()], reviewer=FakeReviewer([outcome]))

    assert result[0].decision == "ask"
    assert result[0].risk_codes == ["REVIEW_FAILURE"]
    assert result[0].reason == REVIEW_FAILURE_REASON


@dataclass
class ConcurrentReviewer:
    active: int = 0
    maximum_active: int = 0

    async def ainvoke(self, messages):
        index = int(str(messages[-1].content).split('"print(')[1].split(')')[0])
        self.active += 1
        self.maximum_active = max(self.maximum_active, self.active)
        await asyncio.sleep((8 - index) * 0.005)
        self.active -= 1
        return {
            "parsed": {"decision": "allow", "risk_codes": ["NONE"], "reason": str(index)},
            "raw": object(),
        }


@pytest.mark.asyncio
async def test_review_calls_limits_concurrency_and_keeps_input_order() -> None:
    reviewer = ConcurrentReviewer()

    results = await review_calls([review_call(index) for index in range(8)], reviewer=reviewer)

    assert reviewer.maximum_active <= 4
    assert [result.reason for result in results] == [str(index) for index in range(8)]
