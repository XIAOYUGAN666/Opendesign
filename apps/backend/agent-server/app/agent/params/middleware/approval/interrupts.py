from __future__ import annotations

from collections.abc import Mapping
from typing import Annotated, Literal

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
    kind: Literal["approval_required"]
    schema_version: Annotated[int, Field(strict=True, ge=1, le=1)]
    actions: tuple[ApprovalActionRequest, ...] = Field(
        min_length=1, max_length=16, strict=False
    )

    @model_validator(mode="after")
    def _validate_actions(self) -> ApprovalInterruptPayload:
        identifiers = [action.tool_call_id for action in self.actions]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("approval action ids must be unique")
        return self


class ApprovalActionDecision(_StrictPublicModel):
    tool_call_id: str = Field(min_length=1, max_length=256)
    option_id: ApprovalOptionId

    @model_validator(mode="after")
    def _reject_controls(self) -> ApprovalActionDecision:
        if _has_control_characters(self.tool_call_id):
            raise ValueError("approval decision contains control characters")
        return self


class ApprovalInterruptResponse(_StrictPublicModel):
    interrupt_id: str = Field(min_length=1, max_length=512)
    decisions: tuple[ApprovalActionDecision, ...] = Field(
        min_length=1, max_length=16, strict=False
    )

    @model_validator(mode="after")
    def _validate_response(self) -> ApprovalInterruptResponse:
        if _has_control_characters(self.interrupt_id):
            raise ValueError("approval interrupt id contains control characters")
        identifiers = [decision.tool_call_id for decision in self.decisions]
        if len(set(identifiers)) != len(identifiers):
            raise ValueError("approval decision ids must be unique")
        return self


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
