from __future__ import annotations

import pytest

from app.agent.params.middleware.approval.interrupts import (
    ApprovalActionDecision,
    ApprovalActionRequest,
    ApprovalDisplay,
    ApprovalInterruptResponse,
)
from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware


def test_human_response_accepts_only_ordered_current_decisions() -> None:
    middleware = ApprovalPolicyMiddleware()
    pending = [
        {
            "toolCallId": identifier,
            "publicAction": ApprovalActionRequest(
                tool_call_id=identifier,
                action_hash="a" * 64,
                display=ApprovalDisplay(title="操作", summary="测试"),
                reason="需要决定。",
                allowed_options=("deny", "once", "thread"),
                grant_descriptor={"descriptor_hash": "b" * 64, "display": "精确范围"},
            ).model_dump(mode="json"),
        }
        for identifier in ("first", "second")
    ]
    assert middleware._human_response(
        ApprovalInterruptResponse(
            interrupt_id="real-interrupt",
            decisions=(
                ApprovalActionDecision(tool_call_id="first", option_id="deny"),
                ApprovalActionDecision(tool_call_id="second", option_id="thread"),
            ),
        ),
        pending,
    ) == [(pending[0], "deny"), (pending[1], "thread")]

    with pytest.raises(ValueError):
        middleware._human_response(
            ApprovalInterruptResponse(
                interrupt_id="real-interrupt",
                decisions=(
                    ApprovalActionDecision(tool_call_id="second", option_id="thread"),
                    ApprovalActionDecision(tool_call_id="first", option_id="deny"),
                ),
            ),
            pending,
        )
