from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.agent.params.middleware.approval.grants import ExactActionGrantDescriptor
from app.agent.params.middleware.approval.interrupts import (
    ApprovalActionDecision,
    ApprovalActionRequest,
    ApprovalDisplay,
    ApprovalGrantDisplay,
    ApprovalInterruptPayload,
    ApprovalInterruptResponse,
    build_approval_action,
)
from app.agent.params.middleware.approval.normalizer import ActionNormalizer
from app.agent.run_context import EffectiveRunContext


def effective() -> EffectiveRunContext:
    return EffectiveRunContext(
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        project_id=uuid4(),
        workspace_binding_version=1,
        workspace_snapshot_id=uuid4(),
        workspace_run_lease_id=uuid4(),
        sandbox_generation=1,
        sandbox_network_mode="offline",
        permission_profile="ask_user",
        permission_profile_revision=1,
        reviewer_route="human",
    )


def action() -> object:
    return ActionNormalizer().normalize(
        {"id": "call_01", "name": "execute", "args": {"command": "echo result"}}
    )


def test_public_interrupt_is_strict_ordered_and_json_round_trippable() -> None:
    """Rejects the extra or reordered fields that could widen an approval."""

    request = build_approval_action(
        tool_call={
            "id": "call_01",
            "name": "execute",
            "args": {"command": "echo result"},
        },
        action=action(),
        reason_code="HUMAN_REVIEW_REQUIRED",
        grant_descriptor=ExactActionGrantDescriptor(normalized_action_hash="a" * 64),
        effective=effective(),
    )
    payload = ApprovalInterruptPayload(
        kind="approval_required", schema_version=1, actions=[request]
    )

    serialized = payload.model_dump(mode="json")
    assert serialized["kind"] == "approval_required"
    assert serialized["schema_version"] == 1
    assert serialized["actions"][0]["tool_call_id"] == "call_01"
    assert serialized["actions"][0]["allowed_options"] == ["deny", "once", "thread"]
    assert (
        ApprovalInterruptPayload.model_validate_json(payload.model_dump_json())
        == payload
    )

    with pytest.raises(ValidationError):
        ApprovalInterruptPayload.model_validate({**serialized, "grant": "forged"})
    with pytest.raises(ValidationError):
        ApprovalInterruptPayload.model_validate({**serialized, "schema_version": True})
    for required in ("kind", "schema_version"):
        with pytest.raises(ValidationError):
            ApprovalInterruptPayload.model_validate(
                {key: value for key, value in serialized.items() if key != required}
            )


def test_thread_option_requires_a_safe_server_grant_projection() -> None:
    """A public card must not invent a thread-scoped option from action text."""

    display = ApprovalDisplay(
        title="执行命令", summary="离线工作区", detail="echo result"
    )
    with pytest.raises(ValidationError):
        ApprovalActionRequest(
            tool_call_id="call_01",
            action_hash="a" * 64,
            display=display,
            reason="需要你的明确决定。",
            allowed_options=["deny", "once", "thread"],
        )

    request = ApprovalActionRequest(
        tool_call_id="call_01",
        action_hash="a" * 64,
        display=display,
        reason="需要你的明确决定。",
        allowed_options=["deny", "once", "thread"],
        grant_descriptor=ApprovalGrantDisplay(
            descriptor_hash="b" * 64,
            display="仅允许当前对话中的精确操作",
        ),
    )
    assert request.allowed_options == ("deny", "once", "thread")


def test_response_rejects_extra_and_non_exact_decisions() -> None:
    """The response transports choices only, in pending-action order."""

    response = ApprovalInterruptResponse(
        interrupt_id="real-interrupt-id",
        decisions=[ApprovalActionDecision(tool_call_id="call_01", option_id="once")],
    )
    assert response.model_dump(mode="json") == {
        "interrupt_id": "real-interrupt-id",
        "decisions": [{"tool_call_id": "call_01", "option_id": "once"}],
    }
    with pytest.raises(ValidationError):
        ApprovalInterruptResponse.model_validate(
            {**response.model_dump(), "action_hash": "a" * 64}
        )
    with pytest.raises(ValidationError):
        ApprovalInterruptResponse.model_validate(
            {"interrupt_id": "id\n", "decisions": response.model_dump()["decisions"]}
        )
