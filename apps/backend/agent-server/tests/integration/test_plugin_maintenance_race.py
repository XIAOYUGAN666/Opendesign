"""Registry ownership tests; no Provider/engineering or native-secret proof."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from app.agent.plugin_runtime.registry import PluginRegistry, PluginRuntimeError
from app.agent.plugin_runtime.types import (
    HostSnapshotV2,
    InstalledPluginPublicationV1,
    MaintenanceCompletionV1,
    MaintenanceRequestV1,
)
from tests.agent.test_plugin_contract_schema import publication, snapshot


async def ready_registry(*, clock=None, state="idle"):
    registry = PluginRegistry(**({"clock": clock} if clock else {}))
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    payload = snapshot()
    payload["executionObservations"][0]["state"] = state
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    await registry.attached(initial.hostGeneration, 1, initial.connectors[0], object())
    return registry, initial


def maintenance(registry, descriptor):
    return MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=registry.resource(descriptor),
        expectedRevision=registry.revision,
        action="verify",
    )


@pytest.mark.asyncio
async def test_background_unknown_stays_busy():
    registry, initial = await ready_registry(state="unknown")
    request = maintenance(registry, initial.connectors[0])
    assert (await registry.begin_maintenance(request)).status == "unverifiable"


@pytest.mark.asyncio
async def test_key_replace_delete_and_verify_use_same_resource_protection():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    request = maintenance(registry, value)
    assert (await registry.begin_maintenance(request)).status == "granted"
    with pytest.raises(PluginRuntimeError, match="resourceInMaintenance"):
        async with registry.admit(value):
            pytest.fail("ordinary call during maintenance")
    async with registry.admit_verification(value, operation_id=request.operationId):
        assert (
            await registry.begin_maintenance(maintenance(registry, value))
        ).status == "busy"
        with pytest.raises(PluginRuntimeError):
            await registry.finish_maintenance(
                MaintenanceCompletionV1(**request.model_dump(), observed="completed")
            )
    await registry.finish_maintenance(
        MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    )
    with pytest.raises(PluginRuntimeError):
        async with registry.admit_verification(value, operation_id=request.operationId):
            pytest.fail("finished operation borrowed")


@pytest.mark.asyncio
async def test_disable_does_not_revoke_retained_descriptor():
    registry = PluginRegistry()
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    initial = HostSnapshotV2.model_validate(snapshot())
    await registry.replace(initial)
    value = initial.connectors[0]
    await registry.attached(initial.hostGeneration, initial.revision, value, object())
    scope = SimpleNamespace(
        reference="ps_retained",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    await registry.acquire_scope(scope)
    disabled = initial.model_copy(update={"revision": 2, "connectors": []})
    await registry.replace(disabled)
    assert await registry.eligible() == ()
    async with registry.admit_scope(value, scope_ref=scope.reference):
        pass
    await registry.release_scope(scope.reference)
    with pytest.raises(PluginRuntimeError):
        async with registry.admit_scope(value, scope_ref=scope.reference):
            pytest.fail("released scope was admitted")


@pytest.mark.asyncio
async def test_two_threads_release_independently():
    registry = PluginRegistry()
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    initial = HostSnapshotV2.model_validate(snapshot())
    await registry.replace(initial)
    value = initial.connectors[0]
    await registry.attached(initial.hostGeneration, initial.revision, value, object())
    scopes = [
        SimpleNamespace(
            reference="ps_" + str(i),
            thread_id=uuid4(),
            _plugins=(SimpleNamespace(descriptor=value),),
        )
        for i in range(2)
    ]
    for scope in scopes:
        await registry.acquire_scope(scope)
    await registry.release_scope(scopes[0].reference)
    async with registry.admit_scope(value, scope_ref=scopes[1].reference):
        pass


@pytest.mark.asyncio
async def test_capture_and_maintenance_never_both_win():
    import asyncio

    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scope = SimpleNamespace(
        reference="ps_race",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    barrier = asyncio.Event()

    async def pin():
        await barrier.wait()
        try:
            await registry.acquire_scope(scope)
            return True
        except PluginRuntimeError:
            return False

    async def maintain():
        await barrier.wait()
        return (
            await registry.begin_maintenance(maintenance(registry, value))
        ).status == "granted"

    tasks = [asyncio.create_task(pin()), asyncio.create_task(maintain())]
    barrier.set()
    captured, granted = await asyncio.gather(*tasks)
    assert captured != granted


@pytest.mark.asyncio
async def test_stale_and_repeated_observation_cannot_refresh_idle():
    now = [100.0]
    registry, initial = await ready_registry(clock=lambda: now[0])
    now[0] += 4
    await registry.replace(initial.model_copy(update={"revision": 2}))
    now[0] += 1
    assert (
        await registry.begin_maintenance(maintenance(registry, initial.connectors[0]))
    ).status == "unverifiable"


@pytest.mark.asyncio
async def test_authoritative_empty_capture_uses_production_adapter(monkeypatch):
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition

    composition = PluginRuntimeComposition()
    monkeypatch.setattr(
        run_scope, "get_plugin_runtime_composition", lambda: composition
    )
    monkeypatch.setattr(
        run_scope,
        "get_skill_runtime_registry",
        lambda: SimpleNamespace(
            make_run_snapshot=lambda: SimpleNamespace(close=lambda: None)
        ),
    )
    with pytest.raises(PluginRuntimeError, match="leaseExpired"):
        await run_scope.capture_logical_scope(uuid4(), uuid4())
    payload = snapshot()
    payload.update(connectors=[], installations=[], executionObservations=[])
    await composition.registry.replace(HostSnapshotV2.model_validate(payload))
    scope = await run_scope.capture_logical_scope(uuid4(), uuid4())
    assert scope._plugins == ()
    assert scope.reference in composition.registry._scopes
    await run_scope.release_logical_scope(scope.reference, scope.thread_id)
    assert scope.reference not in composition.registry._scopes


@pytest.mark.asyncio
async def test_r2_pending_capture_does_not_hold_r1_resource(monkeypatch):
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition

    composition = PluginRuntimeComposition()
    monkeypatch.setattr(
        run_scope, "get_plugin_runtime_composition", lambda: composition
    )
    newer = publication()
    newer["configurationRevision"] = 2
    newer["configuration"]["revision"] = 2
    newer["configuration"]["pendingApply"] = True
    await composition.registry.publish(
        InstalledPluginPublicationV1.model_validate(newer)
    )
    payload = snapshot()
    payload.update(
        connectors=[],
        executionObservations=[],
        installations=[
            {
                "resource": composition.registry.resource(
                    InstalledPluginPublicationV1.model_validate(newer)
                ).model_dump(),
                "enabled": True,
                "generation": 0,
            }
        ],
    )
    await composition.registry.replace(HostSnapshotV2.model_validate(payload))
    with pytest.raises(PluginRuntimeError, match="resourceNotReady"):
        await run_scope.capture_logical_scope(uuid4(), uuid4())
    assert composition.registry._scopes == {}


@pytest.mark.asyncio
async def test_resume_and_other_thread_run_insertion_block_terminal_commit():
    registry, initial = await ready_registry()
    thread = uuid4()
    scope = SimpleNamespace(
        reference="ps_original",
        thread_id=thread,
        _plugins=(SimpleNamespace(descriptor=initial.connectors[0]),),
    )
    await registry.acquire_scope(scope)
    epoch, _ = await registry.settlement_boundary(scope.reference)
    await registry.register_admission(scope.reference)
    assert not await registry.settle_scope(scope.reference, epoch, set())
    epoch, pending = await registry.settlement_boundary(scope.reference)
    other = SimpleNamespace(reference="ps_next", thread_id=thread, _plugins=())
    await registry.acquire_scope(other)
    assert not await registry.settle_scope(scope.reference, epoch, pending)


async def terminal_fixture(
    monkeypatch,
    *,
    status="success",
    tasks=None,
    queued=False,
    attempt="completed",
    missing=False,
    read_error=False,
    race=False,
    history=0,
    checkpoint_missing=False,
):
    from contextlib import asynccontextmanager

    import langgraph_sdk
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition
    from pydantic import SecretStr

    composition = PluginRuntimeComposition()
    registry = composition.registry
    monkeypatch.setattr(
        run_scope, "get_plugin_runtime_composition", lambda: composition
    )
    monkeypatch.setattr(
        run_scope,
        "get_skill_runtime_registry",
        lambda: SimpleNamespace(
            make_run_snapshot=lambda: SimpleNamespace(close=lambda: None)
        ),
    )
    payload = snapshot()
    payload.update(connectors=[], installations=[], executionObservations=[])
    await registry.replace(HostSnapshotV2.model_validate(payload))
    scope = await run_scope.capture_logical_scope(uuid4(), uuid4())
    token = await registry.register_admission(scope.reference)
    run_id = str(uuid4())
    record = {
        "run_id": run_id,
        "thread_id": str(scope.thread_id),
        "status": status,
        "metadata": {
            run_scope.PLUGIN_SCOPE_KEY: scope.reference,
            run_scope.PLUGIN_ADMISSION_KEY: token,
        },
    }
    calls = []
    old_records = [
        {**record, "run_id": str(uuid4()), "status": "success", "metadata": {}}
        for _ in range(history)
    ]

    async def list_runs(thread, **kwargs):
        calls.append("list")
        active_status = kwargs.pop("status", None)
        assert kwargs["limit"] == 100 and kwargs["offset"] >= 0
        records = ([] if missing else [record]) + old_records
        if queued:
            records.append(
                {**record, "run_id": str(uuid4()), "status": "pending", "metadata": {}}
            )
        if active_status is not None:
            records = [value for value in records if value["status"] == active_status]
        return records[kwargs["offset"] : kwargs["offset"] + kwargs["limit"]]

    async def get_run(thread, actual_run_id):
        calls.append("get")
        if read_error:
            raise TimeoutError("PRIVATE-SDK-ERROR")
        assert actual_run_id == run_id
        return record

    async def get_state(thread):
        calls.append("state")
        if race:
            await registry.register_admission(scope.reference)
        return {
            "checkpoint": {} if checkpoint_missing else {"checkpoint_id": str(uuid4())},
            "next": [],
            "tasks": tasks or [],
            "interrupts": [],
        }

    async def search_items(namespace, **kwargs):
        calls.append("attempts")
        from datetime import UTC, datetime

        from app.agent.params.middleware.approval.gate import ExecutionAttempt
        from langgraph.store.memory import InMemoryStore

        assert kwargs["filter"] == {
            "identity": {"logicalRunId": str(scope.logical_run_id)},
            "state": {"$ne": "completed"},
        }

        value = ExecutionAttempt(
            attemptKey="a" * 64,
            identity={
                "schemaVersion": 2,
                "logicalRunId": str(scope.logical_run_id),
                "threadId": str(scope.thread_id),
                "toolCallId": "fixture-call",
                "workspaceId": str(uuid4()),
                "workspaceBindingVersion": 1,
                "permissionProfileRevision": 1,
                "normalizedActionHash": "a" * 64,
            },
            permitId=uuid4(),
            state=attempt,
            claimedAt=datetime.now(UTC),
        ).storage_value()
        memory = InMemoryStore()
        for index in range(history):
            memory.put(
                namespace,
                f"old-{index}",
                {
                    **value,
                    "identity": {**value["identity"], "logicalRunId": str(uuid4())},
                },
                index=False,
            )
        memory.put(namespace, "current", value, index=False)
        return {
            "items": [
                {"value": item.value}
                for item in memory.search(
                    namespace,
                    filter=kwargs["filter"],
                    limit=kwargs["limit"],
                    offset=kwargs["offset"],
                )
            ]
        }

    client = SimpleNamespace(
        runs=SimpleNamespace(list=list_runs, get=get_run),
        threads=SimpleNamespace(get_state=get_state),
        store=SimpleNamespace(search_items=search_items),
    )

    @asynccontextmanager
    async def open_client(**kwargs):
        yield client

    monkeypatch.setattr(langgraph_sdk, "get_client", open_client)
    monkeypatch.setattr(
        run_scope,
        "load_permission_profile_control_environment",
        lambda _: SimpleNamespace(
            agent_server_url="http://127.0.0.1:8199",
            agent_server_runtime_token=SecretStr("sdk-test-only"),
        ),
    )
    return composition, scope, calls


@pytest.mark.asyncio
@pytest.mark.parametrize("status", ["success", "error", "timeout", "interrupted"])
async def test_official_terminal_readback_releases_only_this_scope(monkeypatch, status):
    from app.agent.plugin_runtime import run_scope

    composition, scope, calls = await terminal_fixture(monkeypatch, status=status)
    other = SimpleNamespace(reference="ps_other", thread_id=uuid4(), _plugins=())
    await composition.registry.acquire_scope(other)
    assert await run_scope.settle_logical_scope(scope.reference) == "released"
    assert calls == ["list", "list", "list", "get", "state", "attempts"]
    assert other.reference in composition.registry._scopes


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "options,expected",
    [
        ({"tasks": [{"interrupts": [{"id": "approval"}]}]}, "retained"),
        ({"queued": True}, "retained"),
        ({"attempt": "unknown"}, "retained"),
        ({"missing": True}, "unverifiable"),
        ({"read_error": True}, "unverifiable"),
        ({"race": True}, "unverifiable"),
        ({"checkpoint_missing": True}, "unverifiable"),
    ],
)
async def test_pending_unknown_and_concurrent_resume_retain_scope(
    monkeypatch, options, expected
):
    from app.agent.plugin_runtime import run_scope

    composition, scope, _ = await terminal_fixture(monkeypatch, **options)
    assert await run_scope.settle_logical_scope(scope.reference) == expected
    assert scope.reference in composition.logical_scopes
    assert scope.reference in composition.registry._scopes


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "attempt,expected", [("completed", "released"), ("unknown", "retained")]
)
async def test_recent_scope_and_filtered_attempts_settle_with_over_1000_old_records(
    monkeypatch, attempt, expected
):
    from app.agent.plugin_runtime import run_scope

    _, scope, calls = await terminal_fixture(monkeypatch, history=1001, attempt=attempt)
    assert await run_scope.settle_logical_scope(scope.reference) == expected
    assert calls == ["list", "list", "list", "get", "state", "attempts"]


@pytest.mark.asyncio
async def test_missing_admission_beyond_bounded_history_never_releases(monkeypatch):
    from app.agent.plugin_runtime import run_scope

    composition, scope, _ = await terminal_fixture(
        monkeypatch, history=1001, missing=True
    )
    assert await run_scope.settle_logical_scope(scope.reference) == "unverifiable"
    assert scope.reference in composition.registry._scopes


@pytest.mark.asyncio
async def test_verification_timeout_cannot_finish_from_pre_dispatch_idle():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    request = maintenance(registry, value)
    assert (await registry.begin_maintenance(request)).status == "granted"
    with pytest.raises(TimeoutError):
        async with registry.admit_verification(value, operation_id=request.operationId):
            raise TimeoutError("read still running")
    with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
        await registry.finish_maintenance(
            MaintenanceCompletionV1(**request.model_dump(), observed="completed")
        )
    assert (
        await registry.begin_maintenance(maintenance(registry, value))
    ).status == "busy"
    newer = snapshot()
    newer.update(hostGeneration=initial.hostGeneration, revision=2)
    newer["executionObservations"][0]["sequence"] = 2
    await registry.replace(HostSnapshotV2.model_validate(newer))
    await registry.finish_maintenance(
        MaintenanceCompletionV1(**request.model_dump(), observed="compensated")
    )


@pytest.mark.asyncio
async def test_host_change_revokes_disabled_retained_transport_without_dropping_reference():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scope = SimpleNamespace(
        reference="ps_old_host",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    await registry.acquire_scope(scope)
    await registry.replace(
        initial.model_copy(
            update={"revision": 2, "connectors": [], "executionObservations": []}
        )
    )
    await registry.replace(
        initial.model_copy(
            update={
                "hostGeneration": str(uuid4()),
                "revision": 1,
                "connectors": [],
                "executionObservations": [],
            }
        )
    )
    with pytest.raises(PluginRuntimeError, match="scopeUnavailable"):
        async with registry.admit_scope(value, scope_ref=scope.reference):
            pytest.fail("old Host authentication admitted")
    assert scope.reference in registry._scopes
    assert (
        await registry.begin_maintenance(maintenance(registry, value))
    ).status == "busy"


@pytest.mark.asyncio
async def test_same_resource_reconnect_retains_scope_and_refreshes_only_transport():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scope = SimpleNamespace(
        reference="ps_reconnect",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    await registry.acquire_scope(scope)
    payload = snapshot()
    payload.update(hostGeneration=initial.hostGeneration, revision=2)
    payload["connectors"][0].update(generation=2, bearerToken="r" * 64)
    payload["installations"][0]["generation"] = 2
    payload["executionObservations"][0].update(generation=2, sequence=1)
    newer = HostSnapshotV2.model_validate(payload)
    await registry.replace(newer)
    await registry.attached(newer.hostGeneration, 2, newer.connectors[0], object())
    actual = await registry.resource_connection(registry.resource(value))
    assert actual.generation == 2
    async with registry.admit_scope(actual, scope_ref=scope.reference):
        pass
    with pytest.raises(PluginRuntimeError, match="generationChanged"):
        async with registry.admit_scope(value, scope_ref=scope.reference):
            pytest.fail("old generation token reused")


@pytest.mark.asyncio
async def test_inventory_omission_requires_exact_uninstall_maintenance():
    registry, initial = await ready_registry()
    empty = initial.model_copy(
        update={
            "revision": 2,
            "connectors": [],
            "installations": [],
            "executionObservations": [],
        }
    )
    with pytest.raises(PluginRuntimeError, match="incompleteInstallationInventory"):
        await registry.replace(empty)
    value = initial.connectors[0]
    request = maintenance(registry, value).model_copy(update={"action": "uninstall"})
    assert (await registry.begin_maintenance(request)).status == "granted"
    await registry.replace(empty)
    with pytest.raises(PluginRuntimeError, match="missingValidatedPublication"):
        await registry.preview(value.identity.packageId)
    decision = await registry.finish_maintenance(
        MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    )
    assert (
        decision.operationId == request.operationId
        and decision.revision == request.expectedRevision
    )
    with pytest.raises(PluginRuntimeError):
        await registry.finish_maintenance(
            MaintenanceCompletionV1(**request.model_dump(), observed="completed")
        )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "generation,state,expected",
    [(0, None, "granted"), (1, None, "unverifiable"), (1, "unknown", "unverifiable")],
)
async def test_first_key_requires_authoritative_never_started_inventory(
    generation, state, expected
):
    registry = PluginRegistry()
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    payload = snapshot()
    payload.update(connectors=[], executionObservations=[])
    payload["installations"][0]["generation"] = generation
    if state:
        payload["executionObservations"] = [
            {
                "resource": payload["installations"][0]["resource"],
                "generation": generation,
                "sequence": 0,
                "state": state,
                "ageMilliseconds": 0,
            }
        ]
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    request = MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=initial.installations[0].resource,
        expectedRevision=1,
        action="configure",
    )
    assert (await registry.begin_maintenance(request)).status == expected


@pytest.mark.asyncio
async def test_tool_reply_and_zero_inflight_do_not_prove_background_terminal():
    registry, initial = await ready_registry()
    value = initial.connectors[0]
    scope = SimpleNamespace(
        reference="ps_background",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=value),),
    )
    await registry.acquire_scope(scope)
    epoch, pending = await registry.settlement_boundary(scope.reference)
    async with registry.admit_scope(value, scope_ref=scope.reference):
        pass
    assert not await registry.settle_scope(scope.reference, epoch, pending)
    payload = snapshot()
    payload.update(hostGeneration=initial.hostGeneration, revision=2)
    payload["executionObservations"][0]["sequence"] = 2
    await registry.replace(HostSnapshotV2.model_validate(payload))
    assert await registry.settle_scope(scope.reference, epoch, pending)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "changed",
    ["secret", "positiveGeneration", "hostGeneration", "unknown", "running", "history"],
)
async def test_first_key_completion_preserves_original_grant_after_publication(changed):
    registry = PluginRegistry()
    old = publication()
    old.update(configurationRevision=0, resourceRevision=0, secretRevision=0)
    old["configuration"].update(revision=0, effectiveResourceRevision=0)
    await registry.publish(InstalledPluginPublicationV1.model_validate(old))
    payload = snapshot()
    payload.update(connectors=[], executionObservations=[])
    payload["installations"] = [
        {
            "resource": registry.resource(
                InstalledPluginPublicationV1.model_validate(old)
            ).model_dump(),
            "enabled": True,
            "generation": 0,
        }
    ]
    initial = HostSnapshotV2.model_validate(payload)
    await registry.replace(initial)
    request = MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=initial.installations[0].resource,
        expectedRevision=1,
        action="configure",
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    updated = {**old, "secretRevision": 1}
    if changed == "history":
        await registry.publish(
            InstalledPluginPublicationV1.model_validate(publication())
        )
        running_payload = snapshot()
        running_payload["revision"] = 2
        running_snapshot = HostSnapshotV2.model_validate(running_payload)
        await registry.replace(running_snapshot)
        await registry.attached(
            running_snapshot.hostGeneration, 2, running_snapshot.connectors[0], object()
        )
    await registry.publish(InstalledPluginPublicationV1.model_validate(updated))
    payload["revision"] = 3 if changed == "history" else 2
    payload["installations"][0]["resource"]["secretRevision"] = 1
    if changed in {"positiveGeneration", "unknown", "running"}:
        payload["installations"][0]["generation"] = 1
    if changed in {"unknown", "running"}:
        payload["executionObservations"] = [
            {
                "resource": payload["installations"][0]["resource"],
                "generation": 1,
                "sequence": 0,
                "state": changed,
                "ageMilliseconds": 0,
            }
        ]
    if changed == "hostGeneration":
        payload["hostGeneration"] = str(uuid4())
    await registry.replace(HostSnapshotV2.model_validate(payload))
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    if changed != "secret":
        with pytest.raises(PluginRuntimeError):
            await registry.finish_maintenance(completion)
        assert registry.resource_key(request.resource) in registry._maintenance
    else:
        decision = await registry.finish_maintenance(completion)
        assert decision.resource == request.resource
        assert decision.operationId == request.operationId
        assert decision.revision == 1
        with pytest.raises(PluginRuntimeError):
            await registry.finish_maintenance(completion)


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "initial_generation,changed",
    [
        (0, None),
        (1, None),
        (0, "secret"),
        (0, "host"),
        (0, "generation"),
        (0, "revision"),
        (0, "rollback"),
        (0, "oldBarrier"),
        (0, "currentBarrier"),
    ],
)
async def test_first_prepare_finishes_only_original_never_started_grant(
    initial_generation, changed
):
    registry = PluginRegistry()
    old = publication()
    old.update(configurationRevision=0, resourceRevision=0, secretRevision=0)
    old["configuration"].update(revision=0, effectiveResourceRevision=0)
    old_publication = InstalledPluginPublicationV1.model_validate(old)
    await registry.publish(old_publication)
    payload = snapshot()
    payload.update(connectors=[], executionObservations=[])
    old_resource = registry.resource(old_publication)
    payload["installations"] = [
        {
            "resource": old_resource.model_dump(),
            "enabled": True,
            "generation": initial_generation,
        }
    ]
    if initial_generation:
        payload["executionObservations"] = [
            {
                "resource": old_resource.model_dump(),
                "generation": 1,
                "sequence": 1,
                "state": "idle",
                "ageMilliseconds": 0,
            }
        ]
    await registry.replace(HostSnapshotV2.model_validate(payload))
    request = MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=old_resource,
        expectedRevision=1,
        action="configure",
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    prepared = publication()
    prepared["secretRevision"] = 1 if changed == "secret" else 0
    if changed == "revision":
        prepared.update(configurationRevision=2, resourceRevision=2)
        prepared["configuration"].update(revision=2, effectiveResourceRevision=2)
    await registry.publish(InstalledPluginPublicationV1.model_validate(prepared))
    payload = snapshot()
    payload["revision"] = 2
    payload["connectors"][0]["secretRevision"] = prepared["secretRevision"]
    payload["installations"][0]["resource"]["secretRevision"] = prepared[
        "secretRevision"
    ]
    payload["executionObservations"][0].update(state="unknown", sequence=0)
    payload["executionObservations"][0]["resource"]["secretRevision"] = prepared[
        "secretRevision"
    ]
    if changed == "host":
        payload["hostGeneration"] = str(uuid4())
    if changed == "generation":
        payload["connectors"][0]["generation"] = 2
        payload["installations"][0]["generation"] = 2
        payload["executionObservations"][0]["generation"] = 2
    if changed == "revision":
        payload["connectors"][0].update(configurationRevision=2, resourceRevision=2)
        payload["installations"][0]["resource"].update(
            configurationRevision=2, resourceRevision=2
        )
        payload["executionObservations"][0]["resource"].update(
            configurationRevision=2, resourceRevision=2
        )
    current = HostSnapshotV2.model_validate(payload)
    await registry.replace(current)
    await registry.attached(current.hostGeneration, 2, current.connectors[0], object())
    if changed == "rollback":
        payload["revision"] = 3
        payload["connectors"][0]["generation"] = 2
        payload["installations"][0]["generation"] = 2
        payload["executionObservations"][0]["generation"] = 2
        newer = HostSnapshotV2.model_validate(payload)
        await registry.replace(newer)
        await registry.attached(newer.hostGeneration, 3, newer.connectors[0], object())
        payload.update(revision=4, connectors=[])
        payload["installations"][0]["generation"] = 1
        await registry.replace(HostSnapshotV2.model_validate(payload))
    if changed in {"oldBarrier", "currentBarrier"}:
        resource = (
            old_resource
            if changed == "oldBarrier"
            else registry.resource(current.connectors[0])
        )
        registry._required_observations[registry.resource_key(resource)] = {1: 0}
    completion = MaintenanceCompletionV1(**request.model_dump(), observed="completed")
    candidate = SimpleNamespace(
        reference="ps_prepare_race",
        thread_id=uuid4(),
        _plugins=(SimpleNamespace(descriptor=current.connectors[0]),),
    )
    with pytest.raises(PluginRuntimeError):
        await registry.acquire_scope(candidate)
    assert candidate.reference not in registry._scopes
    if initial_generation or changed:
        with pytest.raises(PluginRuntimeError):
            await registry.finish_maintenance(completion)
    else:
        assert (await registry.finish_maintenance(completion)).resource == old_resource
        for action in ("configure", "verify", "update", "uninstall"):
            next_request = MaintenanceRequestV1(
                operationId=str(uuid4()),
                resource=registry.resource(current.connectors[0]),
                expectedRevision=registry.revision,
                action=action,
            )
            assert (
                await registry.begin_maintenance(next_request)
            ).status == "unverifiable"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "original_cfg,target_cfg,prepared,changed_values,allowed,observed",
    [
        (1, 1, True, False, True, "completed"),
        (5, 5, True, False, True, "completed"),
        (0, 1, True, False, True, "completed"),
        (0, 2, True, False, False, "completed"),
        (5, 6, True, False, False, "completed"),
        (5, 5, False, False, True, "completed"),
        (5, 5, False, True, False, "completed"),
        (5, 6, False, True, False, "completed"),
        (5, 6, False, True, True, "compensated"),
    ],
)
async def test_never_started_completion_follows_actual_original_configuration_cas(
    original_cfg,
    target_cfg,
    prepared,
    changed_values,
    allowed,
    observed,
):
    from copy import deepcopy

    registry = PluginRegistry()
    original = publication()
    original.update(
        configurationRevision=original_cfg, resourceRevision=0, secretRevision=0
    )
    original["configuration"].update(
        revision=original_cfg,
        effectiveResourceRevision=0,
        ordinarySchema={
            "type": "object",
            "properties": {"units": {"type": "string"}},
            "additionalProperties": False,
            "required": ["units"],
        },
        values={"units": "m"} if original_cfg else {},
    )
    original_pub = InstalledPluginPublicationV1.model_validate(original)
    await registry.publish(original_pub)
    original_resource = registry.resource(original_pub)
    payload = snapshot()
    payload.update(
        connectors=[],
        executionObservations=[],
        installations=[
            {
                "resource": original_resource.model_dump(),
                "enabled": True,
                "generation": 0,
            }
        ],
    )
    await registry.replace(HostSnapshotV2.model_validate(payload))
    request = MaintenanceRequestV1(
        operationId=str(uuid4()),
        resource=original_resource,
        expectedRevision=1,
        action="configure",
    )
    assert (await registry.begin_maintenance(request)).status == "granted"
    target = deepcopy(original)
    target.update(
        configurationRevision=target_cfg,
        resourceRevision=target_cfg if prepared else 0,
        secretRevision=0 if prepared else 1,
    )
    target["configuration"].update(
        revision=target_cfg,
        effectiveResourceRevision=target_cfg if prepared else 0,
        values={"units": "mm" if changed_values else "m"},
    )
    target_pub = InstalledPluginPublicationV1.model_validate(target)
    await registry.publish(target_pub)
    target_resource = registry.resource(target_pub)
    payload.update(
        revision=2,
        installations=[
            {
                "resource": target_resource.model_dump(),
                "enabled": True,
                "generation": 1 if prepared else 0,
            }
        ],
    )
    if prepared:
        descriptor = {**snapshot()["connectors"][0], **target_resource.model_dump()}
        payload["connectors"] = [descriptor]
        payload["executionObservations"] = [
            {
                "resource": target_resource.model_dump(),
                "generation": 1,
                "sequence": 0,
                "state": "unknown",
                "ageMilliseconds": 0,
            }
        ]
    current = HostSnapshotV2.model_validate(payload)
    await registry.replace(current)
    if prepared:
        await registry.attached(
            current.hostGeneration, 2, current.connectors[0], object()
        )
    completion = MaintenanceCompletionV1(**request.model_dump(), observed=observed)
    if allowed:
        assert (
            await registry.finish_maintenance(completion)
        ).resource == original_resource
    else:
        with pytest.raises(PluginRuntimeError, match="resourceUnverifiable"):
            await registry.finish_maintenance(completion)
