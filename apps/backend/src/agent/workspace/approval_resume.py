from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from src.agent.approvals.state_client import PendingApprovalSnapshot
from src.agent.approvals.normalizer import action_from_storage
from src.agent.approvals.policy import PermissionPolicy
from src.agent.runtime.run_context import EffectiveRunContext, reviewer_route_for_profile
from src.agent.workspace.sandbox.lifecycle import network_mode_for_profile
from src.agent.workspace.workspace_draft import DraftReference
from src.agent.tools.user_input_contract import UserInputPromptV1


class ApprovalResumeError(RuntimeError):
    """A resume-only category that cannot authorize a replacement session."""

    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class ApprovalResumeResolution:
    effective_run_context: EffectiveRunContext
    draft_reference: DraftReference | None = None


class ApprovalResumeResolver:
    """Resolve a current checkpoint through its durable task draft or lazy context."""

    def __init__(
        self,
        *,
        api: Any,
        workspace_resolver: Any,
    ) -> None:
        self._api = api
        self._workspace_resolver = workspace_resolver

    async def resolve(
        self,
        *,
        thread_id: UUID,
        pending: PendingApprovalSnapshot,
    ) -> ApprovalResumeResolution:
        effective = pending.effective_run_context
        self._validate_frozen_context(thread_id, pending, effective)

        resolved = await self._resolve_current_binding(thread_id)
        if (
            resolved.binding.workspace_id != effective.workspace_id
            or resolved.binding.workspace_binding_version
            != effective.workspace_binding_version
        ):
            raise ApprovalResumeError("WORKSPACE_BINDING_CHANGED")

        if effective.workspace_task_id is not None:
            reference = pending.workspace_draft
            if (
                reference is None
                or reference.task_id != effective.workspace_task_id
                or reference.logical_run_id != effective.logical_run_id
                or effective.workspace_overlay_version is None
                or reference.overlay_version
                not in {
                    effective.workspace_overlay_version,
                    effective.workspace_overlay_version + 1,
                }
            ):
                raise ApprovalResumeError("WORKSPACE_TASK_OVERLAY_STAGE_NOT_FOUND")
            try:
                await self._api.get_workspace_task_draft(reference)
            except Exception as error:
                category = getattr(error, "category", None)
                if category in {
                    "WORKSPACE_TASK_NOT_FOUND",
                    "WORKSPACE_TASK_EXPIRED",
                    "WORKSPACE_TASK_OVERLAY_STAGE_NOT_FOUND",
                    "WORKSPACE_BINDING_CHANGED",
                }:
                    raise ApprovalResumeError(category) from error
                raise ApprovalResumeError("SANDBOX_SESSION_LOST") from error
            return ApprovalResumeResolution(
                effective_run_context=effective,
                draft_reference=reference,
            )

        if (
            pending.workspace_draft is not None
            or effective.workspace_overlay_version is not None
            or effective.workspace_run_lease_id is not None
            or effective.workspace_snapshot_id is not None
            or effective.sandbox_generation is not None
        ):
            # Retained-generation checkpoints are retired; never reconnect an
            # environment without the current durable task/draft authority.
            raise ApprovalResumeError("SANDBOX_SESSION_LOST")
        return ApprovalResumeResolution(effective_run_context=effective)

    @staticmethod
    def _validate_frozen_context(
        thread_id: UUID,
        pending: PendingApprovalSnapshot,
        effective: EffectiveRunContext,
    ) -> None:
        if pending.thread_id != thread_id or effective.thread_id != thread_id:
            raise ApprovalResumeError("WORKSPACE_BINDING_CHANGED")
        profile = effective.permission_profile
        if (
            effective.reviewer_route != reviewer_route_for_profile(profile)
            or effective.sandbox_network_mode != network_mode_for_profile(profile)
        ):
            raise ApprovalResumeError("PERMISSION_PROFILE_UNAVAILABLE")
        if (
            profile != "ask_user"
            and not any(isinstance(value.payload, UserInputPromptV1) for value in pending.interrupts)
            and not _is_mcp_approval(pending, effective)
        ):
            raise ApprovalResumeError("PERMISSION_PROFILE_UNAVAILABLE")

    async def _resolve_current_binding(self, thread_id: UUID) -> Any:
        try:
            return await self._workspace_resolver.resolve(thread_id)
        except ApprovalResumeError:
            raise
        except Exception as error:
            category = getattr(error, "category", None)
            if category == "WORKSPACE_BINDING_CHANGED":
                raise ApprovalResumeError(category) from error
            raise ApprovalResumeError("SANDBOX_SESSION_LOST") from error


def _is_mcp_approval(
    pending: PendingApprovalSnapshot, effective: EffectiveRunContext
) -> bool:
    # A per-tool approval can require a human under any Workspace profile.
    # Recheck only the committed actions represented by the current interrupt.
    public_actions = {
        action.tool_call_id: action.action_hash
        for interrupt in pending.interrupts
        if not isinstance(interrupt.payload, UserInputPromptV1)
        for action in interrupt.payload.actions
    }
    matched_actions = set()
    policy = PermissionPolicy()
    for record in pending.pending_actions:
        if not isinstance(record, dict) or record.get("route") != "human":
            return False
        call_id = record.get("toolCallId")
        if not isinstance(call_id, str) or call_id in matched_actions:
            return False
        try:
            action = action_from_storage(record.get("action"))
        except (KeyError, ValueError):
            return False
        if (
            action.kind != "mcp"
            or public_actions.get(call_id) != action.normalized_action_hash
            or policy.evaluate(
                profile=effective.permission_profile,
                action=action,
                effective=effective,
                matching_grant=None,
            ).route != "human"
        ):
            return False
        matched_actions.add(call_id)
    return bool(public_actions) and matched_actions == public_actions.keys()
