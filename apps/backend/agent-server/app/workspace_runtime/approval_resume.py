from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.agent.approval_state import PendingApprovalSnapshot
from app.agent.run_context import EffectiveRunContext
from app.workspace_runtime.workspace_draft import DraftReference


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
        if (
            effective.permission_profile != "ask_user"
            or effective.reviewer_route != "human"
            or effective.sandbox_network_mode != "offline"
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
