from __future__ import annotations

from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.agent.params.middleware.approval.grants import ExactActionGrantDescriptor
from app.agent.params.middleware.approval.interrupts import (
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
        web_access_enabled=False,
        thread_id=uuid4(),
        logical_run_id=uuid4(),
        workspace_id=uuid4(),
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
        action_requests=[{"name": "execute", "args": request.model_dump(mode="json")}],
        review_configs=[
            {"action_name": "execute", "allowed_decisions": ["approve", "reject"]}
        ],
    )

    serialized = payload.model_dump(mode="json")
    assert serialized["action_requests"][0]["args"]["tool_call_id"] == "call_01"
    assert serialized["action_requests"][0]["args"]["allowed_options"] == [
        "deny",
        "once",
        "thread",
    ]
    assert (
        ApprovalInterruptPayload.model_validate_json(payload.model_dump_json())
        == payload
    )

    with pytest.raises(ValidationError):
        ApprovalInterruptPayload.model_validate({**serialized, "grant": "forged"})
    with pytest.raises(ValidationError):
        ApprovalInterruptPayload.model_validate({**serialized, "schema_version": True})
    for required in ("action_requests", "review_configs"):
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
        decisions=[{"type": "approve"}],
    )
    assert response.model_dump(mode="json") == {
        "decisions": [{"type": "approve"}],
        "grant_requests": [],
    }
    with pytest.raises(ValidationError):
        ApprovalInterruptResponse.model_validate(
            {**response.model_dump(), "action_hash": "a" * 64}
        )
    with pytest.raises(ValidationError):
        ApprovalInterruptResponse.model_validate(
            {"interrupt_id": "id\n", "decisions": response.model_dump()["decisions"]}
        )
