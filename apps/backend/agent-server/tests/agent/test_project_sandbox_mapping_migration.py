from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from langgraph.store.memory import InMemoryStore
from pydantic import ValidationError

from app.project_runtime.sandbox.repository import (
    SANDBOX_MAPPING_NAMESPACE,
    LegacyProjectSandboxGenerationRecord,
    LegacySandboxGenerationRecord,
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxRepositoryError,
    SandboxStoreRepository,
    legacy_sandbox_mapping_key,
)


def _v2_payload(*, project_id=None, state: str = "creating") -> dict[str, object]:
    return {
        "schemaVersion": 2,
        "projectId": str(project_id or uuid4()),
        "workspaceBindingVersion": 2,
        "generation": 4,
        "creationCorrelationId": str(uuid4()),
        "sandboxId": None if state == "creating" else "provider-private-id",
        "networkMode": "offline",
        "permissionProfileRevision": 7,
        "state": state,
        "leaseId": str(uuid4()),
        "threadId": str(uuid4()),
        "updatedAt": "2026-09-12T00:00:00Z",
    }


def test_v2_record_is_legacy_only_and_keeps_its_original_project_identity() -> None:
    payload = _v2_payload()
    legacy = LegacyProjectSandboxGenerationRecord.model_validate(payload)
    assert legacy.sandbox_id is None
    assert legacy.state == "creating"
    assert legacy.storage_value() == payload

    invalid_state = _v2_payload(state="interrupted")
    invalid_state["networkMode"] = "online"
    missing_correlation = _v2_payload()
    missing_correlation["creationCorrelationId"] = None
    naive_timestamp = _v2_payload()
    naive_timestamp["updatedAt"] = "2026-09-12T00:00:00"
    extra_field = _v2_payload()
    extra_field["unexpected"] = True
    for value in (invalid_state, missing_correlation, naive_timestamp, extra_field):
        with pytest.raises(ValidationError):
            LegacyProjectSandboxGenerationRecord.model_validate(value)


@pytest.mark.asyncio
async def test_legacy_project_mapping_never_becomes_a_new_thread_generation() -> None:
    project_id, legacy_thread, new_thread = uuid4(), uuid4(), uuid4()
    old_payload = _v2_payload(project_id=project_id, state="running")
    old_payload["threadId"] = str(legacy_thread)
    store = InMemoryStore()
    await store.aput(
        SANDBOX_MAPPING_NAMESPACE,
        legacy_sandbox_mapping_key(project_id),
        old_payload,
        index=False,
    )
    repository = SandboxStoreRepository(store)

    assert await repository.get(project_id, new_thread) is None
    legacy = await repository.get_legacy_for_migration(project_id)
    assert isinstance(legacy, LegacyProjectSandboxGenerationRecord)
    assert legacy.thread_id == legacy_thread

    created = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=2,
        lease_id=uuid4(),
        thread_id=new_thread,
        network_mode="offline",
        permission_profile_revision=1,
        template_id="workspace-tools-v1",
        template_fingerprint="b" * 64,
        expected=None,
    )
    assert isinstance(created, SandboxGenerationRecord)
    assert created.thread_id == new_thread
    assert created.generation == 1


@pytest.mark.asyncio
async def test_stale_exact_record_cannot_replace_a_newer_thread_generation() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    project_id, thread_id = uuid4(), uuid4()
    first = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=thread_id,
        network_mode="offline",
        permission_profile_revision=1,
        template_id="workspace-tools-v1",
        template_fingerprint="c" * 64,
        expected=None,
    )
    active = await repository.activate_generation(first, sandbox_id="opaque-provider-id")
    idle = await repository.mark_idle(active)
    disposing = await repository.mark_cleanup_required(idle)
    disposed = await repository.mark_killed(disposing)
    replacement = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=thread_id,
        network_mode="offline",
        permission_profile_revision=1,
        template_id="workspace-tools-v1",
        template_fingerprint="c" * 64,
        expected=disposed,
    )

    assert replacement.generation == 2
    with pytest.raises(SandboxMappingConflict):
        await repository.transition(active, state="disposing")


@pytest.mark.asyncio
async def test_schema_v1_record_remains_visible_to_explicit_legacy_recovery() -> None:
    project_id = uuid4()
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
    store = InMemoryStore()
    await store.aput(
        SANDBOX_MAPPING_NAMESPACE,
        legacy_sandbox_mapping_key(project_id),
        legacy_payload,
        index=False,
    )
    repository = SandboxStoreRepository(store)

    assert await repository.get(project_id, uuid4()) is None
    legacy = await repository.get_legacy_for_migration(project_id)
    assert isinstance(legacy, LegacySandboxGenerationRecord)
    assert legacy.storage_value()["updatedAt"] == "2026-09-12T00:00:00Z"
