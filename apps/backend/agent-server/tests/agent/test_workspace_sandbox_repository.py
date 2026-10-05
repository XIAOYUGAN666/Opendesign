from __future__ import annotations

import asyncio
from uuid import uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from app.workspace_runtime.sandbox.repository import (
    SANDBOX_MAPPING_NAMESPACE,
    PublicSandboxStoreAdapter,
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxRepositoryError,
    SandboxStoreRepository,
    sandbox_mapping_key,
)

_TEMPLATE_ID = "workspace-tools-v1"
_TEMPLATE_FINGERPRINT = "a" * 64


@pytest.mark.asyncio
@pytest.mark.parametrize("schema_version", [1, 2])
async def test_retired_sandbox_schemas_are_rejected(schema_version: int) -> None:
    workspace_id = uuid4()
    payload = {
        "schemaVersion": schema_version,
        "workspaceId": str(workspace_id),
        "workspaceBindingVersion": 1,
        "generation": 1,
        "sandboxId": "retired-provider-id",
        "networkMode": "offline",
        "state": "killed",
        "leaseId": None,
        "threadId": None,
        "updatedAt": "2026-09-12T00:00:00Z",
    }
    if schema_version == 2:
        payload.update(creationCorrelationId=str(uuid4()), permissionProfileRevision=1)
    store = InMemoryStore()
    await store.aput(SANDBOX_MAPPING_NAMESPACE, str(workspace_id), payload, index=False)

    with pytest.raises(SandboxRepositoryError, match="SANDBOX_MAPPING_INVALID"):
        await SandboxStoreRepository(store).list_for_recovery()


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
    workspace_id,
    thread_id,
    expected=None,
    generation=1,
):
    reserved = await repository.reserve_generation(
        workspace_id=workspace_id,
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
async def test_each_workspace_conversation_has_an_independent_v3_mapping() -> None:
    store = InMemoryStore()
    repository = SandboxStoreRepository(store)
    workspace_id = uuid4()
    thread_ids = (uuid4(), uuid4())

    records = [
        await _create(repository, workspace_id=workspace_id, thread_id=thread_id)
        for thread_id in thread_ids
    ]

    assert records[0].state == records[1].state == "active"
    assert records[0].thread_id != records[1].thread_id
    assert records[0].generation == records[1].generation == 1
    assert SANDBOX_MAPPING_NAMESPACE == ("workspace-runtime", "sandboxes")
    assert sandbox_mapping_key(workspace_id, thread_ids[0]) != sandbox_mapping_key(
        workspace_id, thread_ids[1]
    )
    assert await repository.get(workspace_id, thread_ids[0]) == records[0]
    assert await repository.get(workspace_id, thread_ids[1]) == records[1]
    assert "private-" not in repr(records[0])
    item = await store.aget(
        SANDBOX_MAPPING_NAMESPACE, sandbox_mapping_key(workspace_id, thread_ids[0])
    )
    assert item is not None
    assert item.value["schemaVersion"] == 3
    assert item.value["templateFingerprint"] == _TEMPLATE_FINGERPRINT


@pytest.mark.asyncio
async def test_concurrent_same_thread_reservation_admits_one_generation() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    workspace_id, thread_id = uuid4(), uuid4()

    async def reserve():
        return await repository.reserve_generation(
            workspace_id=workspace_id,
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
    reservations = [
        result for result in results if isinstance(result, SandboxGenerationRecord)
    ]
    failures = [
        result for result in results if isinstance(result, SandboxMappingConflict)
    ]
    assert len(reservations) == 1
    assert len(failures) == 1
    assert len(await repository.list_records()) == 1


@pytest.mark.asyncio
async def test_exact_cas_and_disposed_generation_tombstone_are_thread_local() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    workspace_id, thread_id = uuid4(), uuid4()
    first = await _create(repository, workspace_id=workspace_id, thread_id=thread_id)
    disposing = await repository.mark_cleanup_required(first)
    disposed = await repository.mark_killed(disposing)
    assert disposed.state == "disposed"
    assert disposed.sandbox_id is None
    assert disposed.lease_id is None

    second = await _create(
        repository,
        workspace_id=workspace_id,
        thread_id=thread_id,
        expected=disposed,
        generation=2,
    )
    with pytest.raises(SandboxMappingConflict):
        await repository.mark_cleanup_required(first)
    assert await repository.get(workspace_id, thread_id) == second
    assert await repository.get(workspace_id, uuid4()) is None


@pytest.mark.asyncio
async def test_public_store_adapter_preserves_keys_when_listing_v3_records() -> None:
    public_store = FakePublicStoreClient()
    repository = SandboxStoreRepository(PublicSandboxStoreAdapter(public_store))
    workspace_id = uuid4()
    thread_ids = (uuid4(), uuid4())
    records = [
        await _create(repository, workspace_id=workspace_id, thread_id=thread_id)
        for thread_id in thread_ids
    ]

    listed = await repository.list_records()
    assert {record.thread_id for record in listed} == set(thread_ids)
    assert all(record.state == "active" for record in listed)
    assert all("private-" not in repr(record) for record in records)


@pytest.mark.asyncio
async def test_rebind_run_requires_exact_thread_and_updates_activity() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    workspace_id, thread_id = uuid4(), uuid4()
    record = await _create(repository, workspace_id=workspace_id, thread_id=thread_id)

    rebound = await repository.rebind_run(record, lease_id=uuid4())
    assert rebound.lease_id != record.lease_id
    assert rebound.generation == record.generation
    assert await repository.get(workspace_id, thread_id) == rebound
    with pytest.raises(SandboxMappingConflict):
        await repository.rebind_run(record, lease_id=uuid4())


@pytest.mark.asyncio
async def test_stale_exact_record_cannot_replace_a_newer_thread_generation() -> None:
    repository = SandboxStoreRepository(InMemoryStore())
    workspace_id, thread_id = uuid4(), uuid4()
    first = await repository.reserve_generation(
        workspace_id=workspace_id,
        workspace_binding_version=1,
        lease_id=uuid4(),
        thread_id=thread_id,
        network_mode="offline",
        permission_profile_revision=1,
        template_id="workspace-tools-v1",
        template_fingerprint="c" * 64,
        expected=None,
    )
    active = await repository.activate_generation(
        first, sandbox_id="opaque-provider-id"
    )
    idle = await repository.mark_idle(active)
    disposing = await repository.mark_cleanup_required(idle)
    disposed = await repository.mark_killed(disposing)
    replacement = await repository.reserve_generation(
        workspace_id=workspace_id,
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
        await repository.mark_cleanup_required(active)
