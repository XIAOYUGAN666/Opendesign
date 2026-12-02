from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime
from uuid import UUID, uuid4

from src.agent.permission_profile.repository import (
    PermissionProfileError,
    PermissionProfileRepository,
)
from src.agent.permission_profile.rules import (
    RuleDefinition,
    WorkspacePermissionRule,
    WorkspacePermissionRules,
)
from src.agent.permission_profile.types import (
    ApplicationPermissionProfile,
    ApplicationPermissionProfileSnapshot,
    PermissionProfile,
    ThreadPermissionSelection,
)
from src.agent.runtime.run_context import RunPermissionSnapshot
from src.agent.workspace.thread_binding import ThreadBinding


class ApplicationPermissionProfileService:
    """Versioned defaults for new runs. Resource lifecycle never participates in writes."""

    def __init__(
        self,
        repository: PermissionProfileRepository,
        *,
        now: Callable[[], datetime] | None = None,
        writer_lock: asyncio.Lock | None = None,
    ) -> None:
        self._repository = repository
        self._now = now or (lambda: datetime.now(UTC))
        self._writer_lock = writer_lock or asyncio.Lock()

    async def get_or_initialize(self) -> ApplicationPermissionProfile:
        async with self._writer_lock:
            return await self._read_or_initialize()

    async def get_snapshot(self) -> ApplicationPermissionProfileSnapshot:
        return ApplicationPermissionProfileSnapshot(record=await self.get_or_initialize())

    async def update(
        self, profile: PermissionProfile, expected_revision: int
    ) -> ApplicationPermissionProfile:
        async with self._writer_lock:
            current = await self._read_or_initialize()
            if current.revision != expected_revision:
                raise PermissionProfileError("PERMISSION_PROFILE_CONFLICT")
            replacement = ApplicationPermissionProfile(
                profile=profile,
                revision=current.revision + 1,
                schemaVersion=1,
                updatedAt=self._now(),
            )
            await self._put(replacement)
            return replacement

    async def reset(self, expected_revision: int) -> ApplicationPermissionProfile:
        return await self.update("ask_user", expected_revision)

    async def get_thread_profile(self, thread_id: UUID) -> ThreadPermissionSelection:
        async with self._writer_lock:
            return await self._read_thread(thread_id)

    async def set_thread_profile(
        self, thread_id: UUID, profile: PermissionProfile, expected_revision: int
    ) -> ThreadPermissionSelection:
        async with self._writer_lock:
            current = await self._read_thread(thread_id)
            if current.revision != expected_revision:
                raise PermissionProfileError("PERMISSION_PROFILE_CONFLICT")
            replacement = ThreadPermissionSelection(
                profile=profile,
                revision=current.revision + 1,
                schemaVersion=1,
                updatedAt=self._now(),
            )
            await self._repository.put_thread(thread_id, replacement)
            return replacement

    async def resolve_for_run(
        self,
        thread_id: UUID,
        logical_run_id: UUID,
        binding: ThreadBinding,
        *,
        require_existing: bool = False,
    ) -> RunPermissionSnapshot:
        async with self._writer_lock:
            snapshot = await self._repository.get_run(thread_id, logical_run_id)
            if snapshot is not None:
                if (snapshot.workspace_id, snapshot.workspace_binding_version) != (
                    binding.workspace_id,
                    binding.workspace_binding_version,
                ):
                    raise PermissionProfileError("PERMISSION_BINDING_CONFLICT")
                return snapshot
            if require_existing:
                raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE")

            override = await self._repository.get_thread(thread_id)
            selection = override if override is not None else await self._read_or_initialize()
            rules = await self._read_rules(binding)
            snapshot = RunPermissionSnapshot(
                threadId=thread_id,
                logicalRunId=logical_run_id,
                workspaceId=binding.workspace_id,
                workspaceBindingVersion=binding.workspace_binding_version,
                permissionProfile=selection.profile,
                permissionProfileRevision=selection.revision,
                rulesRevision=rules.revision,
                rules=rules.rules,
            )
            await self._repository.put_run(snapshot)
            return snapshot

    async def get_rules(self, binding: ThreadBinding) -> WorkspacePermissionRules:
        async with self._writer_lock:
            return await self._read_rules(binding)

    async def update_rules(
        self,
        binding: ThreadBinding,
        expected_revision: int,
        *,
        add: RuleDefinition | None = None,
        remove: UUID | None = None,
    ) -> WorkspacePermissionRules:
        async with self._writer_lock:
            current = await self._read_rules(binding)
            if current.revision != expected_revision:
                raise PermissionProfileError("PERMISSION_PROFILE_CONFLICT")
            rules = tuple(entry for entry in current.rules if entry.id != remove)
            if add is not None:
                if any(entry.rule == add for entry in rules):
                    return current
                rules = (*rules, WorkspacePermissionRule(id=uuid4(), rule=add))
            elif len(rules) == len(current.rules):
                return current
            replacement = WorkspacePermissionRules(
                workspaceId=binding.workspace_id,
                bindingVersion=binding.workspace_binding_version,
                revision=current.revision + 1,
                rules=rules,
            )
            await self._repository.put_rules(replacement)
            return replacement

    async def _read_rules(self, binding: ThreadBinding) -> WorkspacePermissionRules:
        current = await self._repository.get_rules(binding.workspace_id)
        if current is None or current.binding_version != binding.workspace_binding_version:
            return WorkspacePermissionRules(
                workspaceId=binding.workspace_id,
                bindingVersion=binding.workspace_binding_version,
                revision=current.revision if current is not None else 0,
            )
        return current

    async def _read_thread(self, thread_id: UUID) -> ThreadPermissionSelection:
        selection = await self._repository.get_thread(thread_id)
        if selection is not None:
            return selection
        default = await self._read_or_initialize()
        return ThreadPermissionSelection(
            profile=default.profile, revision=0, schemaVersion=1, updatedAt=default.updated_at
        )

    async def _read_or_initialize(self) -> ApplicationPermissionProfile:
        current = await self._repository.get()
        if current is not None:
            return current
        record = ApplicationPermissionProfile(
            profile="ask_user", revision=1, schemaVersion=1, updatedAt=self._now()
        )
        await self._put(record)
        return record

    async def _put(self, record: ApplicationPermissionProfile) -> None:
        try:
            await self._repository.put(record)
        except Exception as error:
            # An acknowledgement failure is reconciled by reading the Store.
            # Never retain a process-local state that blocks unrelated runs.
            raise PermissionProfileError("PERMISSION_PROFILE_UNAVAILABLE") from error
