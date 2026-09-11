from __future__ import annotations

from app.agent.params.middleware.approval.middleware import ApprovalPolicyMiddleware


def test_human_response_accepts_only_deny_once_or_thread_for_the_exact_batch() -> None:
    middleware = ApprovalPolicyMiddleware()
    pending = [{"toolCallId": "first"}, {"toolCallId": "second"}]
    assert middleware._human_response(
        {
            "decisions": [
                {"toolCallId": "second", "decision": "thread"},
                {"toolCallId": "first", "decision": "deny"},
            ]
        },
        pending,
    ) == [(pending[1], "thread"), (pending[0], "deny")]
