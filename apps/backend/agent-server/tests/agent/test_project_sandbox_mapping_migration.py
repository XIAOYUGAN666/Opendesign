from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from langgraph.store.memory import InMemoryStore
from pydantic import ValidationError

from app.project_runtime.sandbox.repository import (
    SANDBOX_MAPPING_NAMESPACE,
    LegacySandboxGenerationRecord,
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxRepositoryError,
    SandboxStoreRepository,
)


def _v2_payload(*, state: str = "creating") -> dict[str, object]:
    return {
        "schemaVersion": 2,
        "projectId": str(uuid4()),
        "workspaceBindingVersion": 2,
        "generation": 4,
        "creationCorrelationId": str(uuid4()),
        "sandboxId": None,
        "networkMode": "online",
        "permissionProfileRevision": 7,
        "state": state,
        "leaseId": str(uuid4()),
        "threadId": str(uuid4()),
        "updatedAt": "2026-09-12T00:00:00Z",
    }


def test_v2_record_requires_a_safe_create_time_identity_and_valid_state() -> None:
    """A missing reservation identity or invalid online interrupt would enable unsafe reuse."""

    payload = _v2_payload()
    creating = SandboxGenerationRecord.model_validate(payload)
    assert creating.sandbox_id is None
    assert creating.state == "creating"
    assert creating.storage_value() == payload

    running_without_remote = _v2_payload(state="running")
    online_interrupted = _v2_payload(state="interrupted")
    online_interrupted["sandboxId"] = "provider-private-id"
    missing_correlation = _v2_payload()
    missing_correlation["creationCorrelationId"] = None
    naive_timestamp = _v2_payload()
    naive_timestamp["updatedAt"] = "2026-09-12T00:00:00"
    extra_field = _v2_payload()
    extra_field["unexpected"] = True

    for payload in (
        running_without_remote,
        online_interrupted,
        missing_correlation,
        naive_timestamp,
        extra_field,
    ):
        with pytest.raises(ValidationError):
            SandboxGenerationRecord.model_validate(payload)


@pytest.mark.asyncio
async def test_reservation_activation_and_terminal_cas_never_overwrite_a_newer_generation() -> None:
    """A stale lifecycle writer must not activate or kill a replacement generation."""

    repository = SandboxStoreRepository(InMemoryStore())
    project_id, lease_id, thread_id = uuid4(), uuid4(), uuid4()
    reserved = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=3,
        lease_id=lease_id,
        thread_id=thread_id,
        network_mode="online",
        permission_profile_revision=8,
        expected=None,
    )

    assert reserved.state == "creating"
    assert reserved.sandbox_id is None
    assert reserved.generation == 1
    assert reserved.network_mode == "online"
    assert reserved.permission_profile_revision == 8
    assert UUID(str(reserved.creation_correlation_id)) == reserved.creation_correlation_id
    assert set(reserved.storage_value()) == {
        "schemaVersion",
        "projectId",
        "workspaceBindingVersion",
        "generation",
        "creationCorrelationId",
        "sandboxId",
        "networkMode",
        "permissionProfileRevision",
        "state",
        "leaseId",
        "threadId",
        "updatedAt",
    }

    running = await repository.activate_generation(
        reserved, sandbox_id="provider-private-id"
    )
    recovery = await repository.mark_recovery_required(running)
    with pytest.raises(SandboxMappingConflict):
        await repository.mark_cleanup_required(running)
    cleanup = await repository.mark_cleanup_required(recovery)
    killed = await repository.mark_killed(cleanup)
    replacement = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=3,
        lease_id=lease_id,
        thread_id=thread_id,
        network_mode="offline",
        permission_profile_revision=9,
        expected=killed,
    )

    assert (running.state, recovery.state, cleanup.state, killed.state) == (
        "running",
        "recovery_required",
        "cleanup_required",
        "killed",
    )
    assert replacement.generation == 2
    assert replacement.network_mode == "offline"
    assert "provider-private-id" not in repr(running)


@pytest.mark.asyncio
async def test_legacy_mapping_is_recovery_only_and_killed_tombstone_seeds_next_generation() -> None:
    """Connecting a mutable v1 mapping would guess its missing profile/correlation identity."""

    project_id = uuid4()
    store = InMemoryStore()
    legacy_payload = {
        "schemaVersion": 1,
        "projectId": str(project_id),
        "workspaceBindingVersion": 1,
        "generation": 3,
        "sandboxId": "legacy-private-id",
        "networkMode": "offline",
        "state": "killed",
        "leaseId": None,
        "threadId": None,
        "updatedAt": datetime(2026, 9, 12, tzinfo=UTC).isoformat(),
    }
    await store.aput(
        SANDBOX_MAPPING_NAMESPACE,
        str(project_id),
        legacy_payload,
        index=False,
    )
    repository = SandboxStoreRepository(store)

    with pytest.raises(SandboxRepositoryError, match="SANDBOX_LEGACY_MAPPING"):
        await repository.get(project_id)
    legacy = await repository.get_legacy_for_migration(project_id)
    assert isinstance(legacy, LegacySandboxGenerationRecord)
    replacement = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=2,
        lease_id=uuid4(),
        thread_id=uuid4(),
        network_mode="offline",
        permission_profile_revision=4,
        expected=legacy,
    )
    assert replacement.generation == 4


@pytest.mark.asyncio
async def test_unknown_mapping_schema_blocks_a_new_reservation_without_overwrite() -> None:
    """Overwriting an unparseable mapping would discard the only cleanup evidence."""

    project_id = uuid4()
    store = InMemoryStore()
    invalid_value = {"schemaVersion": 99, "projectId": str(project_id)}
    await store.aput(
        SANDBOX_MAPPING_NAMESPACE,
        str(project_id),
        invalid_value,
        index=False,
    )
    repository = SandboxStoreRepository(store)

    with pytest.raises(SandboxRepositoryError, match="SANDBOX_MAPPING_INVALID"):
        await repository.reserve_generation(
            project_id=project_id,
            workspace_binding_version=1,
            lease_id=uuid4(),
            thread_id=uuid4(),
            network_mode="offline",
            permission_profile_revision=1,
            expected=None,
        )

    item = await store.aget(SANDBOX_MAPPING_NAMESPACE, str(project_id))
    assert item is not None and item.value == invalid_value
