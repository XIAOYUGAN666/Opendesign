from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from uuid import UUID

from app.agent.approval_state import PendingApprovalSnapshot
from app.agent.run_context import EffectiveRunContext
from app.permission_profile.types import ApplicationPermissionProfile
from app.project_runtime.recovery import mapping_matches_unresolved_lease
from app.project_runtime.sandbox.lifecycle import network_mode_for_profile
from app.project_runtime.sandbox.repository import (
    SandboxGenerationRecord,
    SandboxRepositoryError,
    SandboxStoreRepository,
)
from app.project_runtime.session import WorkspaceLease, WorkspaceSnapshot
from app.project_runtime.workspace_draft import DraftReference


class ApprovalResumeError(RuntimeError):
    """A resume-only category that cannot authorize a replacement session."""

    def __init__(self, category: str) -> None:
        super().__init__(category)
        self.category = category


@dataclass(frozen=True, slots=True)
class ApprovalResumeResolution:
    effective_run_context: EffectiveRunContext
    lease: WorkspaceLease | None
    snapshot: WorkspaceSnapshot | None
    record: SandboxGenerationRecord | None
    draft_reference: DraftReference | None = None


class ApprovalResumeResolver:
    """Resolve one checkpoint-owned, retained offline session by exact identity."""

    def __init__(
        self,
        *,
        api: Any,
        project_resolver: Any,
        repository: SandboxStoreRepository,
    ) -> None:
        self._api = api
        self._project_resolver = project_resolver
        self._repository = repository

    async def resolve(
        self,
        *,
        thread_id: UUID,
        pending: PendingApprovalSnapshot,
        current_profile: ApplicationPermissionProfile,
    ) -> ApprovalResumeResolution:
        effective = pending.effective_run_context
        self._validate_frozen_context(thread_id, pending, effective, current_profile)

        resolved = await self._resolve_current_binding(thread_id)
        if (
            resolved.binding.project_id != effective.project_id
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
                lease=None,
                snapshot=None,
                record=None,
                draft_reference=reference,
            )

        if (
            pending.workspace_draft is not None
            or effective.workspace_run_lease_id is None
            and effective.workspace_snapshot_id is None
            and effective.sandbox_generation is None
        ):
            return ApprovalResumeResolution(
                effective_run_context=effective,
                lease=None,
                snapshot=None,
                record=None,
                draft_reference=None,
            )

        lease = await self._resolve_exact_lease(thread_id, effective)
        record = await self._resolve_exact_record(effective, lease)
        return ApprovalResumeResolution(
            effective_run_context=effective,
            lease=WorkspaceLease(
                lease_id=lease.lease_id,
                project_id=lease.project_id,
                thread_id=lease.thread_id,
                workspace_binding_version=lease.workspace_binding_version,
                state="interrupted",
            ),
            snapshot=WorkspaceSnapshot(snapshot_id=effective.workspace_snapshot_id),
            record=record,
        )

    @staticmethod
    def _validate_frozen_context(
        thread_id: UUID,
        pending: PendingApprovalSnapshot,
        effective: EffectiveRunContext,
        current_profile: ApplicationPermissionProfile,
    ) -> None:
        if pending.thread_id != thread_id or effective.thread_id != thread_id:
            raise ApprovalResumeError("WORKSPACE_BINDING_CHANGED")
        if (
            effective.permission_profile != "ask_user"
            or effective.reviewer_route != "human"
            or effective.sandbox_network_mode != "offline"
            or network_mode_for_profile(current_profile.profile) != "offline"
        ):
            raise ApprovalResumeError("PERMISSION_PROFILE_UNAVAILABLE")

    async def _resolve_current_binding(self, thread_id: UUID) -> Any:
        try:
            return await self._project_resolver.resolve(thread_id)
        except ApprovalResumeError:
            raise
        except Exception as error:
            category = getattr(error, "category", None)
            if category == "WORKSPACE_BINDING_CHANGED":
                raise ApprovalResumeError(category) from error
            raise ApprovalResumeError("SANDBOX_SESSION_LOST") from error

    async def _resolve_exact_lease(
        self, thread_id: UUID, effective: EffectiveRunContext
    ) -> Any:
        try:
            leases = tuple(
                await self._api.list_unresolved_workspace_run_leases(
                    thread_id=thread_id
                )
            )
        except Exception as error:
            raise ApprovalResumeError("SANDBOX_SESSION_LOST") from error
        if len(leases) != 1:
            raise ApprovalResumeError("SANDBOX_SESSION_LOST")
        lease = leases[0]
        if (
            lease.project_id != effective.project_id
            or lease.thread_id != thread_id
            or lease.workspace_binding_version != effective.workspace_binding_version
            or lease.lease_id != effective.workspace_run_lease_id
            or lease.snapshot_id != effective.workspace_snapshot_id
            or lease.sandbox_generation != effective.sandbox_generation
            or lease.state != "interrupted"
            or lease.changeset_id is not None
            or lease.changeset_state is not None
        ):
            raise ApprovalResumeError("SANDBOX_SESSION_LOST")
        return lease

    async def _resolve_exact_record(
        self, effective: EffectiveRunContext, lease: Any
    ) -> SandboxGenerationRecord:
        try:
            record = await self._repository.get(effective.project_id, effective.thread_id)
        except SandboxRepositoryError as error:
            raise ApprovalResumeError("SANDBOX_SESSION_LOST") from error
        if (
            record is None
            or not mapping_matches_unresolved_lease(lease, record)
            or record.workspace_binding_version != effective.workspace_binding_version
            or record.generation != effective.sandbox_generation
            or record.network_mode != "offline"
            or record.permission_profile_revision
            != effective.permission_profile_revision
            or record.state != "idle"
        ):
            raise ApprovalResumeError("SANDBOX_SESSION_LOST")
        return record
