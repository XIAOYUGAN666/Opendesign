import pytest
from pydantic import ValidationError
from langchain.agents.middleware import AgentState

from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.middleware.approval.state import ApprovalMiddlewareState
from app.agent.params.middleware.approval.types import ReviewDecision, ToolIdentity


def test_tool_identity_key_is_stable_and_unambiguous() -> None:
    identity = ToolIdentity(
        connector_instance_id="ci_0123456789abcdef0123456789abcdef",
        tool_name="run_rfem_script",
    )

    assert identity.key == "ci_0123456789abcdef0123456789abcdef:run_rfem_script"


@pytest.mark.parametrize(
    ("decision", "risk_codes"),
    [("allow", ["SCOPE_MISMATCH"]), ("ask", ["NONE"]), ("deny", ["NONE"])],
)
def test_review_decision_rejects_invalid_risk_combinations(
    decision: str,
    risk_codes: list[str],
) -> None:
    with pytest.raises(ValidationError):
        ReviewDecision(decision=decision, risk_codes=risk_codes, reason="invalid")


def test_model_cannot_emit_review_failure() -> None:
    with pytest.raises(ValidationError):
        ReviewDecision(
            decision="ask",
            risk_codes=["REVIEW_FAILURE"],
            reason="provider failed",
        )


def test_middleware_state_declares_only_approval_extensions() -> None:
    assert set(ApprovalMiddlewareState.__annotations__) - set(AgentState.__annotations__) == {
        "task_approval_mode",
        "active_run_approval_mode",
        "task_approval_grants",
        "approval_evaluations",
        "human_approval_resolutions",
        "auto_review_failure_streak",
        "auto_degraded",
    }


def test_runtime_context_accepts_only_lowercase_approval_modes() -> None:
    assert AgentRuntimeContext(approval_mode="auto").approval_mode == "auto"

    for invalid_mode in ("AUTO", "automatic", "manual ", "skip "):
        with pytest.raises(ValidationError):
            AgentRuntimeContext(approval_mode=invalid_mode)
