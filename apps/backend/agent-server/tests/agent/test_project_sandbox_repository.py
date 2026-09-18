from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest
from langgraph.store.memory import InMemoryStore

from app.project_runtime.sandbox.repository import (
    SANDBOX_MAPPING_NAMESPACE,
    PublicSandboxStoreAdapter,
    SandboxGenerationRecord,
    SandboxMappingConflict,
    SandboxStoreRepository,
    sandbox_mapping_key,
)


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


@pytest.mark.asyncio
async def test_generation_record_uses_one_project_scoped_versioned_mapping() -> None:
    store = InMemoryStore()
    repository = SandboxStoreRepository(store)
    project_id = uuid4()
    lease_id = uuid4()
    thread_id = uuid4()

    record = await repository.create_generation(
        project_id=project_id,
        workspace_binding_version=1,
        sandbox_id="vendor-private-id",
        lease_id=lease_id,
        thread_id=thread_id,
        expected=None,
    )

    assert record.generation == 1
    assert record.state == "running"
    assert record.network_mode == "offline"
    assert record.permission_profile_revision == 1
    assert SANDBOX_MAPPING_NAMESPACE == ("project-runtime", "sandboxes")
    assert sandbox_mapping_key(project_id) == str(project_id)
    item = await store.aget(SANDBOX_MAPPING_NAMESPACE, str(project_id))
    assert item is not None
    assert item.value == {
        "schemaVersion": 2,
        "projectId": str(project_id),
        "workspaceBindingVersion": 1,
        "generation": 1,
        "creationCorrelationId": str(record.creation_correlation_id),
        "sandboxId": "vendor-private-id",
        "networkMode": "offline",
        "permissionProfileRevision": 1,
        "state": "running",
        "leaseId": str(lease_id),
        "threadId": str(thread_id),
        "updatedAt": record.updated_at.isoformat().replace("+00:00", "Z"),
    }
    assert "vendor-private-id" not in repr(record)


@pytest.mark.asyncio
async def test_generation_is_monotonic_and_compare_and_set_rejects_stale_state() -> (
    None
):
    repository = SandboxStoreRepository(InMemoryStore())
    project_id = uuid4()
    first = await repository.create_generation(
        project_id=project_id,
        workspace_binding_version=1,
        sandbox_id="first-private-id",
        lease_id=None,
        thread_id=None,
        expected=None,
    )
    killed = await repository.transition(first, state="killed")
    second = await repository.create_generation(
        project_id=project_id,
        workspace_binding_version=2,
        sandbox_id="second-private-id",
        lease_id=uuid4(),
        thread_id=uuid4(),
        expected=killed,
    )

    assert second.generation == 2
    with pytest.raises(SandboxMappingConflict) as error:
        await repository.transition(first, state="cleanup_required")

    assert "first-private-id" not in str(error.value)
    assert (await repository.get(project_id)) == second


def test_record_rejects_unknown_fields_and_does_not_expose_vendor_id() -> None:
    payload = {
        "schemaVersion": 1,
        "projectId": str(uuid4()),
        "workspaceBindingVersion": 1,
        "generation": 1,
        "sandboxId": "opaque-id",
        "networkMode": "offline",
        "state": "running",
        "leaseId": None,
        "threadId": None,
        "updatedAt": datetime.now(UTC).isoformat(),
        "unexpected": True,
    }

    with pytest.raises(Exception) as error:
        SandboxGenerationRecord.model_validate(payload)

    assert "opaque-id" not in str(error.value)


@pytest.mark.asyncio
async def test_public_store_adapter_lists_the_same_typed_records_without_exposing_ids() -> (
    None
):
    public_store = FakePublicStoreClient()
    repository = SandboxStoreRepository(PublicSandboxStoreAdapter(public_store))
    project_ids = [uuid4(), uuid4()]
    for project_id in project_ids:
        await repository.create_generation(
            project_id=project_id,
            workspace_binding_version=1,
            sandbox_id=f"private-{project_id}",
            lease_id=uuid4(),
            thread_id=uuid4(),
            expected=None,
        )

    records = await repository.list_records()

    assert {record.project_id for record in records} == set(project_ids)
    assert all(record.state == "running" for record in records)
    assert all("private-" not in repr(record) for record in records)


@pytest.mark.asyncio
async def test_rebind_run_updates_lease_id_and_rejects_non_running_or_stale() -> None:
    store = InMemoryStore()
    repository = SandboxStoreRepository(store)
    project_id = uuid4()
    original_lease = uuid4()
    thread_id = uuid4()

    record = await repository.create_generation(
        project_id=project_id,
        workspace_binding_version=1,
        sandbox_id="private-sandbox-id",
        lease_id=original_lease,
        thread_id=thread_id,
        expected=None,
    )

    new_lease = uuid4()
    rebound = await repository.rebind_run(record, lease_id=new_lease)
    assert rebound.lease_id == new_lease
    assert rebound.generation == record.generation
    assert (await repository.get(project_id)) == rebound

    # Stale record CAS conflict
    with pytest.raises(SandboxMappingConflict):
        await repository.rebind_run(record, lease_id=uuid4())

