from __future__ import annotations

from src.agent.approvals.gate import ExecutionPermit
from src.agent.approvals.middleware import ApprovalPolicyMiddleware
from src.agent.approvals.state import ApprovalMiddlewareState


def test_checkpoint_state_exposes_only_server_owned_permission_extensions() -> None:
    assert set(ApprovalMiddlewareState.__annotations__) >= {
        "effective_run_context",
        "pending_permission_actions",
        "permission_evaluations",
        "execution_permits",
        "thread_approval_grants",
        "review_attempts",
    }
    assert ApprovalPolicyMiddleware.state_schema is ApprovalMiddlewareState
    assert "permit_id" in ExecutionPermit.model_fields
