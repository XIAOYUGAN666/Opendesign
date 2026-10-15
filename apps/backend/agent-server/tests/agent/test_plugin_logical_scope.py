from contextlib import asynccontextmanager
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.agent.plugin_runtime import run_scope
from app.agent.plugin_runtime.composition import PluginRuntimeComposition
from app.agent.plugin_runtime.catalog import PluginToolCatalog
from app.agent.plugin_runtime.registry import PluginRuntimeError


@pytest.mark.asyncio
async def test_cold_skill_registry_lookup_does_not_block_scope_admission(monkeypatch, tmp_path):
    import threading

    from blockbuster import blockbuster_ctx
    from app.agent.params.skills import registry as skill_registry
    from app.agent.plugin_runtime.types import HostSnapshotV2

    composition = PluginRuntimeComposition()
    await composition.registry.replace(HostSnapshotV2.model_validate({
        "schemaVersion": 2, "hostGeneration": str(uuid4()), "revision": 1,
        "leaseTtlSeconds": 30, "connectors": [], "installations": [],
        "executionObservations": [],
    }))
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AGENT_SERVER_STATE_DIR", raising=False)
    monkeypatch.setattr(skill_registry, "_registry", None)
    loop_thread = threading.get_ident()
    lookup_threads = []

    def real_cold_lookup():
        lookup_threads.append(threading.get_ident())
        return skill_registry.get_skill_runtime_registry()

    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", real_cold_lookup)
    scope_ref = "ps_" + uuid4().hex
    with blockbuster_ctx():
        async with run_scope.capture_registry_inputs(
            composition, uuid4(), uuid4(), scope_ref=scope_ref
        ) as inputs:
            assert inputs.skill_sources == () and inputs.plugins == ()
            await composition.registry.require_open_scope(scope_ref)

    assert lookup_threads and all(thread != loop_thread for thread in lookup_threads)
    assert skill_registry._registry is not None
    with pytest.raises(PluginRuntimeError, match="scopeUnavailable"):
        await composition.registry.require_open_scope(scope_ref)


@pytest.mark.asyncio
async def test_cancelled_skill_source_lookup_leaves_no_scope_pins(monkeypatch, tmp_path):
    import asyncio
    from threading import Event

    from app.agent.params.skills import registry as skill_registry
    from app.agent.plugin_runtime.types import HostSnapshotV2

    composition = PluginRuntimeComposition()
    await composition.registry.replace(HostSnapshotV2.model_validate({
        "schemaVersion": 2, "hostGeneration": str(uuid4()), "revision": 1,
        "leaseTtlSeconds": 30, "connectors": [], "installations": [],
        "executionObservations": [],
    }))
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AGENT_SERVER_STATE_DIR", raising=False)
    monkeypatch.setattr(skill_registry, "_registry", None)
    entered, proceed, finished = Event(), Event(), Event()

    def delayed_real_lookup():
        entered.set()
        try:
            assert proceed.wait(10)
            return skill_registry.get_skill_runtime_registry()
        finally:
            finished.set()

    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", delayed_real_lookup)
    scope_ref = "ps_" + uuid4().hex

    async def capture():
        async with run_scope.capture_registry_inputs(
            composition, uuid4(), uuid4(), scope_ref=scope_ref
        ):
            pytest.fail("Cancelled source lookup must never publish a scope.")

    task = asyncio.create_task(capture())
    try:
        assert await asyncio.to_thread(entered.wait, 10)
        assert composition.writer_lock.locked()
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
        assert not composition.writer_lock.locked()
        with pytest.raises(PluginRuntimeError, match="scopeUnavailable"):
            await composition.registry.require_open_scope(scope_ref)
    finally:
        proceed.set()
        if not task.done():
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        assert await asyncio.to_thread(finished.wait, 10)


@pytest.mark.asyncio
async def test_missing_authoritative_snapshot_is_explicit_preparation_failure(monkeypatch):
    composition = PluginRuntimeComposition()
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    capture = getattr(run_scope, "capture_logical_scope", None)
    assert callable(capture), "production logical scope capture is missing"
    with pytest.raises(PluginRuntimeError, match="leaseExpired"):
        await capture(uuid4(), uuid4())


@pytest.mark.asyncio
async def test_new_message_scope_and_resume_do_not_recapture_latest(monkeypatch, tmp_path):
    composition = PluginRuntimeComposition()
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    capture = getattr(run_scope, "capture_logical_scope", None)
    assert callable(capture), "production logical scope capture is missing"
    closed, captured = [], []

    @asynccontextmanager
    async def capture_inputs(thread_id, logical_run_id, *, scope_ref):
        assert scope_ref.startswith("ps_")
        captured.append(logical_run_id)
        try:
            yield run_scope.CapturedScopeInputs(plugins=())
        finally:
            closed.append(logical_run_id)

    composition.capture_scope_inputs = capture_inputs
    snapshot = SimpleNamespace(root=tmp_path, close=lambda: None)
    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", lambda: SimpleNamespace(make_run_snapshot=lambda: snapshot))
    thread, logical = uuid4(), uuid4()
    a = await capture(thread, logical)
    assert run_scope.resolve_logical_scope(a.reference, thread) is a
    b = await capture(thread, uuid4())
    assert a.logical_run_id != b.logical_run_id and captured == [logical, b.logical_run_id]
    assert not closed
    with pytest.raises(PluginRuntimeError, match="scopeUnavailable"):
        run_scope.resolve_logical_scope(a.reference, uuid4())
    await run_scope.release_logical_scope(a.reference, thread)
    assert closed == [logical]
    with pytest.raises(PluginRuntimeError, match="scopeUnavailable"):
        run_scope.resolve_logical_scope(a.reference, thread)
    await run_scope.release_logical_scope(b.reference, thread)


@pytest.mark.asyncio
async def test_failed_preparation_closes_only_candidate_resources(monkeypatch):
    composition = PluginRuntimeComposition()
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    closed = []

    @asynccontextmanager
    async def acquire(thread, logical, *, scope_ref):
        try:
            yield object()  # Unverifiable authority cannot become an empty scope.
        finally:
            closed.append(scope_ref)

    composition.capture_scope_inputs = acquire
    with pytest.raises(PluginRuntimeError, match="scopePreparationUnavailable"):
        await run_scope.capture_logical_scope(uuid4(), uuid4())
    assert len(closed) == 1 and composition.logical_scopes == {}


@pytest.mark.asyncio
async def test_pending_new_resource_is_explicit_preparation_failure_even_with_desired_descriptor(monkeypatch, tmp_path):
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1, VerifiedToolPreviewV1, ConnectorDescriptorV2, ToolPreferenceV2
    from app.agent.plugin_runtime.preferences import StablePreferenceSnapshot
    from tests.agent.test_plugin_contract_schema import publication, descriptor
    composition = PluginRuntimeComposition()
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    payload = publication()
    payload["resourceRevision"] = 2
    payload["configuration"]["pendingApply"] = True
    preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate(payload))
    value = {**descriptor(), **preview.publication.model_dump(include=set(run_scope.PluginResourceReferenceV2.model_fields))}
    connection = ConnectorDescriptorV2.model_validate(value, context={"publications": {"dlubal-rfem": preview.publication}})
    selection = StablePreferenceSnapshot(identity=preview.publication.identity, revision=1,
        tools=[ToolPreferenceV2(nativeToolName=tool.name, semanticFingerprint=tool.semanticFingerprint, permission="ask") for tool in preview.publication.tools])
    closed = []

    @asynccontextmanager
    async def acquire(thread, logical, *, scope_ref):
        try:
            yield run_scope.CapturedScopeInputs((run_scope.CapturedPluginInput(preview, connection, selection),))
        finally:
            closed.append(scope_ref)

    composition.capture_scope_inputs = acquire
    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", lambda: SimpleNamespace(
        make_run_snapshot=lambda: SimpleNamespace(root=tmp_path, close=lambda: None)))
    scope = None
    thread = uuid4()
    try:
        with pytest.raises(PluginRuntimeError, match="resourceNotReady"):
            scope = await run_scope.capture_logical_scope(thread, uuid4())
    finally:
        if scope is not None:
            await run_scope.release_logical_scope(scope.reference, thread)
    assert len(closed) == 1 and composition.logical_scopes == {}


@pytest.mark.asyncio
@pytest.mark.parametrize("cancellations", [1, 3])
async def test_cancelled_capture_closes_late_real_skill_snapshot_before_releasing_pins(monkeypatch, tmp_path, cancellations):
    import asyncio
    from threading import Event
    from app.agent.params.skills.registry import SkillRuntimeRegistry, SkillRunSnapshot
    composition = PluginRuntimeComposition()
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    registry = SkillRuntimeRegistry(tmp_path / "skills")
    entered, proceed, created = Event(), Event(), Event()
    events = []
    original_make, original_close = registry.make_run_snapshot, SkillRunSnapshot.close

    def delayed_snapshot():
        entered.set()
        assert proceed.wait(10)
        snapshot = original_make()
        events.append("skills_created")
        created.set()
        return snapshot

    def observed_close(snapshot):
        original_close(snapshot)
        events.append("skills_closed")

    monkeypatch.setattr(registry, "make_run_snapshot", delayed_snapshot)
    monkeypatch.setattr(SkillRunSnapshot, "close", observed_close)
    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", lambda: registry)

    @asynccontextmanager
    async def acquire(thread, logical, *, scope_ref):
        try:
            yield run_scope.CapturedScopeInputs(())
        finally:
            events.append("pins_closed")

    composition.capture_scope_inputs = acquire
    capture = asyncio.create_task(run_scope.capture_logical_scope(uuid4(), uuid4()))
    try:
        assert await asyncio.to_thread(entered.wait, 10)
        for _ in range(cancellations):
            capture.cancel()
            await asyncio.sleep(0)
        proceed.set()
        with pytest.raises(asyncio.CancelledError):
            await capture
        assert await asyncio.to_thread(created.wait, 10)
        assert events == ["skills_created", "skills_closed", "pins_closed"]
        assert list((tmp_path / "skills/run-snapshots").iterdir()) == []
        assert composition.logical_scopes == {}
    finally:
        proceed.set()
