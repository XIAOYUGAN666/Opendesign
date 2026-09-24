from __future__ import annotations

import asyncio
from uuid import uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from app.project_runtime.sandbox.repository import (
    SANDBOX_MAPPING_NAMESPACE,
    LegacyProjectSandboxGenerationRecord,
    PublicSandboxStoreAdapter,
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxStoreRepository,
    legacy_sandbox_mapping_key,
    sandbox_mapping_key,
)

_TEMPLATE_ID = "workspace-tools-v1"
_TEMPLATE_FINGERPRINT = "a" * 64


class FakePublicStoreClient:
    def __init__(self) -> None:
        self.items: dict[tuple[tuple[str, ...], str], dict[str, object]] = {}

    async def get_item(self, namespace, key):
        value = self.items.get((tuple(namespace), key))
        if value is None:
            return None
        return {"namespace": list(namespace), "key": key, "value": value}

    async def put_item(self, namespace, key, value, *, index=None):
        assert index is False
        self.items[(tuple(namespace), key)] = dict(value)

    async def search_items(self, namespace, *, limit, offset):
        matches = [
            {"namespace": list(item_namespace), "key": key, "value": value}
            for (item_namespace, key), value in sorted(
                self.items.items(), key=lambda item: item[0][1]
            )
            if item_namespace[: len(namespace)] == tuple(namespace)
        ]
        return {"items": matches[offset : offset + limit]}


async def _create(
    repository: SandboxStoreRepository,
    *,
    project_id,
    thread_id,
    expected=None,
    generation=1,
):
    reserved = await repository.reserve_generation(
        project_id=project_id,
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=thread_id,
        network_mode="offline",
        permission_profile_revision=1,
        template_id=_TEMPLATE_ID,
        template_fingerprint=_TEMPLATE_FINGERPRINT,
        expected=expected,
    )
    assert reserved.generation == generation
    return await repository.activate_generation(
        reserved, sandbox_id=f"private-{thread_id}-{generation}"
    )


@pytest.mark.asyncio
async def test_each_project_conversation_has_an_independent_v3_mapping() -> None:
    store = InMemoryStore()
    repository = SandboxStoreRepository(store)
    project_id = uuid4()
    thread_ids = (uuid4(), uuid4())

    records = [
        await _create(repository, project_id=project_id, thread_id=thread_id)
        for thread_id in thread_ids
    ]

    assert records[0].state == records[1].state == "active"
    assert records[0].thread_id != records[1].thread_id
    assert records[0].generation == records[1].generation == 1
    assert SANDBOX_MAPPING_NAMESPACE == ("project-runtime", "sandboxes")
    assert sandbox_mapping_key(project_id, thread_ids[0]) != sandbox_mapping_key(
        project_id, thread_ids[1]
    )
    assert await repository.get(project_id, thread_ids[0]) == records[0]
    assert await repository.get(project_id, thread_ids[1]) == records[1]
    assert "private-" not in repr(records[0])
    item = await store.aget(
        SANDBOX_MAPPING_NAMESPACE, sandbox_mapping_key(project_id, thread_ids[0])
    )
    assert item is not None
    assert item.value["schemaVersion"] == 3
    assert item.value["templateFingerprint"] == _TEMPLATE_FINGERPRINT


@pytest.mark.asyncio
async def test_concurrent_same_thread_reservation_admits_one_generation() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    project_id, thread_id = uuid4(), uuid4()

    async def reserve():
        return await repository.reserve_generation(
            project_id=project_id,
            workspace_binding_version=1,
            lease_id=uuid4(),
            thread_id=thread_id,
            network_mode="offline",
            permission_profile_revision=1,
            template_id=_TEMPLATE_ID,
            template_fingerprint=_TEMPLATE_FINGERPRINT,
            expected=None,
        )

    results = await asyncio.gather(reserve(), reserve(), return_exceptions=True)
    reservations = [result for result in results if isinstance(result, SandboxGenerationRecord)]
    failures = [result for result in results if isinstance(result, SandboxMappingConflict)]
    assert len(reservations) == 1
    assert len(failures) == 1
    assert len(await repository.list_records()) == 1


@pytest.mark.asyncio
async def test_exact_cas_and_disposed_generation_tombstone_are_thread_local() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    project_id, thread_id = uuid4(), uuid4()
    first = await _create(repository, project_id=project_id, thread_id=thread_id)
    disposing = await repository.mark_cleanup_required(first)
    disposed = await repository.mark_killed(disposing)
    assert disposed.state == "disposed"
    assert disposed.sandbox_id is None
    assert disposed.lease_id is None

    second = await _create(
        repository,
        project_id=project_id,
        thread_id=thread_id,
        expected=disposed,
        generation=2,
    )
    with pytest.raises(SandboxMappingConflict):
        await repository.transition(first, state="disposing")
    assert await repository.get(project_id, thread_id) == second
    assert await repository.get(project_id, uuid4()) is None


@pytest.mark.asyncio
async def test_old_project_keyed_record_is_visible_only_to_legacy_recovery() -> None:
    project_id, old_thread_id, new_thread_id = uuid4(), uuid4(), uuid4()
    old_payload = {
        "schemaVersion": 2,
        "projectId": str(project_id),
        "workspaceBindingVersion": 1,
        "generation": 4,
        "creationCorrelationId": str(uuid4()),
        "sandboxId": "legacy-private-id",
        "networkMode": "offline",
        "permissionProfileRevision": 1,
        "state": "running",
        "leaseId": str(uuid4()),
        "threadId": str(old_thread_id),
        "updatedAt": "2026-09-12T00:00:00Z",
    }
    store = InMemoryStore()
    await store.aput(
        SANDBOX_MAPPING_NAMESPACE,
        legacy_sandbox_mapping_key(project_id),
        old_payload,
        index=False,
    )
    repository = SandboxStoreRepository(store)

    assert await repository.get(project_id, new_thread_id) is None
    legacy = await repository.get_legacy_for_migration(project_id)
    assert isinstance(legacy, LegacyProjectSandboxGenerationRecord)
    assert legacy.thread_id == old_thread_id

    new_record = await _create(
        repository, project_id=project_id, thread_id=new_thread_id
    )
    assert new_record.generation == 1
    assert await repository.get(project_id, old_thread_id) is None
    assert await repository.get(project_id, new_thread_id) == new_record
    recovery_records = await repository.list_for_recovery()
    assert len(recovery_records) == 2


@pytest.mark.asyncio
async def test_public_store_adapter_preserves_keys_when_listing_v3_records() -> None:
    public_store = FakePublicStoreClient()
    repository = SandboxStoreRepository(PublicSandboxStoreAdapter(public_store))
    project_id = uuid4()
    thread_ids = (uuid4(), uuid4())
    records = [
        await _create(repository, project_id=project_id, thread_id=thread_id)
        for thread_id in thread_ids
    ]

    listed = await repository.list_records()
    assert {record.thread_id for record in listed} == set(thread_ids)
    assert all(record.state == "active" for record in listed)
    assert all("private-" not in repr(record) for record in records)


@pytest.mark.asyncio
async def test_rebind_run_requires_exact_thread_and_updates_activity() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    project_id, thread_id = uuid4(), uuid4()
    record = await _create(repository, project_id=project_id, thread_id=thread_id)

    rebound = await repository.rebind_run(record, lease_id=uuid4())
    assert rebound.lease_id != record.lease_id
    assert rebound.generation == record.generation
    assert await repository.get(project_id, thread_id) == rebound
    with pytest.raises(SandboxMappingConflict):
        await repository.rebind_run(record, lease_id=uuid4())
