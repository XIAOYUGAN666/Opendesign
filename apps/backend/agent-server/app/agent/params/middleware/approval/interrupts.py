from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from langchain.agents.middleware.human_in_the_loop import (
    ActionRequest,
    ReviewConfig,
    ApproveDecision,
    RejectDecision,
)

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.agent.params.middleware.approval.grants import GrantDescriptor
from app.agent.params.middleware.approval.presentation import (
    grant_display_for,
    safe_display_for,
    safe_reason_for,
)
from app.agent.params.middleware.approval.types import NormalizedAction, canonical_hash
from app.agent.run_context import EffectiveRunContext

ApprovalOptionId = Literal["deny", "once", "thread"]
_HASH = r"^[0-9a-f]{64}$"


def _has_control_characters(value: str) -> bool:
    return any(ord(character) < 32 or ord(character) == 127 for character in value)


class _StrictPublicModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class ApprovalDisplay(_StrictPublicModel):
    title: str = Field(min_length=1, max_length=80)
    summary: str = Field(min_length=1, max_length=240)
    detail: str | None = Field(default=None, min_length=1, max_length=512)

    @model_validator(mode="after")
    def _reject_controls(self) -> ApprovalDisplay:
        if any(
            _has_control_characters(value)
            for value in (self.title, self.summary, self.detail)
            if value is not None
        ):
            raise ValueError("approval display contains control characters")
        return self


class ApprovalGrantDisplay(_StrictPublicModel):
    descriptor_hash: str = Field(pattern=_HASH)
    display: str = Field(min_length=1, max_length=240)

    @model_validator(mode="after")
    def _reject_controls(self) -> ApprovalGrantDisplay:
        if _has_control_characters(self.display):
            raise ValueError("approval grant display contains control characters")
        return self


class ApprovalActionRequest(_StrictPublicModel):
    tool_call_id: str = Field(min_length=1, max_length=256)
    action_hash: str = Field(pattern=_HASH)
    display: ApprovalDisplay
    reason: str = Field(min_length=1, max_length=240)
    allowed_options: tuple[ApprovalOptionId, ...] = Field(
        min_length=1, max_length=3, strict=False
    )
    grant_descriptor: ApprovalGrantDisplay | None = None

    @model_validator(mode="after")
    def _validate_options(self) -> ApprovalActionRequest:
        if _has_control_characters(self.tool_call_id) or _has_control_characters(
            self.reason
        ):
            raise ValueError("approval action contains control characters")
        if len(set(self.allowed_options)) != len(self.allowed_options):
            raise ValueError("approval options must be unique")
        if "deny" not in self.allowed_options:
            raise ValueError("approval options must contain deny")
        if ("thread" in self.allowed_options) != (self.grant_descriptor is not None):
            raise ValueError("thread approval requires a grant display")
        return self


class ApprovalInterruptPayload(_StrictPublicModel):
    """Official HITL envelope, with an application-owned safe argument projection."""

    action_requests: list[ActionRequest] = Field(min_length=1, max_length=16)
    review_configs: list[ReviewConfig] = Field(min_length=1, max_length=16)

    @property
    def actions(self) -> tuple[ApprovalActionRequest, ...]:
        return tuple(
            ApprovalActionRequest.model_validate(item["args"])
            for item in self.action_requests
        )

    @model_validator(mode="after")
    def _validate_actions(self) -> ApprovalInterruptPayload:
        actions = self.actions
        if len({action.tool_call_id for action in actions}) != len(actions):
            raise ValueError("approval action ids must be unique")
        if len(self.review_configs) != len(actions):
            raise ValueError("invalid review configuration")
        for request, config in zip(
            self.action_requests, self.review_configs, strict=True
        ):
            if config["action_name"] != request["name"] or config[
                "allowed_decisions"
            ] != ["approve", "reject"]:
                raise ValueError("unsupported review configuration")
        return self


class ApprovalInterruptResponse(_StrictPublicModel):
    """Official decisions plus a bounded product extension for exact Thread grants."""

    decisions: list[ApproveDecision | RejectDecision] = Field(
        min_length=1, max_length=16
    )
    grant_requests: tuple[str, ...] = Field(default=(), max_length=16, strict=False)

    @model_validator(mode="before")
    @classmethod
    def _strict_decisions(cls, value):
        if not isinstance(value, dict) or not isinstance(value.get("decisions"), list):
            raise ValueError("invalid decisions")
        for decision in value["decisions"]:
            if not isinstance(decision, dict):
                raise ValueError("invalid decision")
            allowed = (
                {"type"} if decision.get("type") == "approve" else {"type", "message"}
            )
            if (
                decision.get("type") not in {"approve", "reject"}
                or set(decision) - allowed
            ):
                raise ValueError("invalid decision")
            if "message" in decision and (
                not isinstance(decision["message"], str)
                or len(decision["message"]) > 1024
            ):
                raise ValueError("invalid rejection message")
        return value

    @model_validator(mode="after")
    def _validate_grants(self) -> ApprovalInterruptResponse:
        if len(set(self.grant_requests)) != len(self.grant_requests) or any(
            not item or len(item) > 256 or _has_control_characters(item)
            for item in self.grant_requests
        ):
            raise ValueError("invalid grant request")
        return self

    def official_response(self) -> dict[str, object]:
        return {"decisions": self.decisions}


def build_approval_action(
    *,
    tool_call: Mapping[str, object],
    action: NormalizedAction,
    reason_code: str,
    grant_descriptor: GrantDescriptor | None,
    effective: EffectiveRunContext,
) -> ApprovalActionRequest:
    """Create the only public, non-authorizing projection of a pending action."""

    del effective
    tool_call_id = tool_call.get("id")
    if not isinstance(tool_call_id, str):
        raise ValueError("invalid pending tool call")
    display = safe_display_for(tool_call=tool_call, action=action)
    if display is None:
        display = ApprovalDisplay(
            title="无法安全展示的操作",
            summary="此操作不能提供可验证的审批信息。",
        )
        return ApprovalActionRequest(
            tool_call_id=tool_call_id,
            action_hash=action.normalized_action_hash,
            display=display,
            reason=safe_reason_for(reason_code),
            allowed_options=("deny",),
        )
    options: tuple[ApprovalOptionId, ...] = ("deny", "once")
    grant_display = None
    if grant_descriptor is not None:
        grant_display = grant_display_for(grant_descriptor)
        options = (*options, "thread")
    return ApprovalActionRequest(
        tool_call_id=tool_call_id,
        action_hash=action.normalized_action_hash,
        display=display,
        reason=safe_reason_for(reason_code),
        allowed_options=options,
        grant_descriptor=grant_display,
    )


def descriptor_hash_for(grant_descriptor: GrantDescriptor) -> str:
    """Return display correlation only.

    The descriptor itself never crosses the boundary.
    """

    return canonical_hash(grant_descriptor.model_dump(mode="json"))
