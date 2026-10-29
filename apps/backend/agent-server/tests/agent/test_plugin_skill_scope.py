"""Plugin instruction assets share official Skills and logical scope ownership."""

import base64
import hashlib
import json
from pathlib import Path

import pytest
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from langgraph.runtime import Runtime

from app.agent.params.skills.registry import SkillHostSnapshotV1, SkillRuntimeRegistry
from app.agent.params.skills.reload import RefreshingSkillsMiddleware
from tests.integration.test_skill_runtime_control_api import snapshot


def package_path(value):
    skill = value["skills"][0]
    return f".plugin-sources/{skill['sourceIdentity']['sourceId']}/{skill['sourceIdentity']['skillId']}/SKILL.md"


def plugin_skill(*, body=b"PLUGIN_BODY", name="sample-skill"):
    value = snapshot()["skills"][0]
    raw = b"---\nname: " + name.encode() + b"\ndescription: Plugin instructions.\n---\n" + body
    digest = lambda data: "sha256:" + hashlib.sha256(data).hexdigest()
    from tests.agent.test_plugin_contract_schema import publication
    identity = publication()["identity"]
    origin = identity["sourceIdentity"]
    source_id = "plugin-" + hashlib.sha256((origin + "\0" + identity["packageId"]).encode()).hexdigest()[:16]
    inventory = [{"relativePath": "SKILL.md", "sha256": digest(raw), "sizeBytes": len(raw)}]
    value.update(id=source_id + "--" + name, source="plugin",
        digest=digest(json.dumps(inventory, separators=(",", ":")).encode()),
        files=[{"relativePath": "SKILL.md", "digest": digest(raw), "contentBase64": base64.b64encode(raw).decode()}])
    value["sourceIdentity"] = {"kind": "plugin", "sourceId": source_id, "skillId": name,
        "pluginIdentity": identity, "packageVersion": publication()["pluginVersion"], "contentDigest": value["digest"]}
    return value, raw


def local_package_with_nested_skill(name, nested_name="review"):
    digest = lambda data: "sha256:" + hashlib.sha256(data).hexdigest()
    contents = {
        "SKILL.md": f"---\nname: {name}\ndescription: Imported instructions.\n---\nIMPORTED_ROOT\n".encode(),
        f"{nested_name}/SKILL.md": f"---\nname: {nested_name}\ndescription: Nested imported resource.\n---\nIMPORTED_NESTED\n".encode(),
    }
    inventory = [{"relativePath": path, "sha256": digest(raw), "sizeBytes": len(raw)} for path, raw in contents.items()]
    package_id = "local-fixture"
    source_id = "package-" + hashlib.sha256(("local\0" + package_id).encode()).hexdigest()[:16]
    content_digest = digest(json.dumps(inventory, separators=(",", ":")).encode())
    return {"id": source_id + "--" + name, "source": "package", "trusted": True,
        "digest": content_digest, "sourceIdentity": {"kind": "package", "sourceId": source_id, "skillId": name,
            "packageIdentity": {"kind": "local", "packageId": package_id}, "contentDigest": content_digest},
        "files": [{"relativePath": path, "digest": digest(raw), "contentBase64": base64.b64encode(raw).decode()} for path, raw in contents.items()]}


@pytest.mark.asyncio
async def test_local_package_hash_shaped_name_cannot_forge_plugin_composer_identity(tmp_path):
    from tests.agent.test_composer_references import request, capture
    name = "plugin-0123456789abcdef"
    registry = SkillRuntimeRegistry(tmp_path)
    value = snapshot()
    value["skills"] = [local_package_with_nested_skill(name)]
    registry.publish(SkillHostSnapshotV1.model_validate(value))

    frozen = registry.make_run_snapshot()
    try:
        backend = CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(root_dir=frozen.root, virtual_mode=True)})
        middleware = RefreshingSkillsMiddleware(backend=backend, sources=frozen.discovery_sources)
        update = await middleware.abefore_agent({}, Runtime(), {})
        req = request(f":skill[Spoof]{{name={name}--review}}")
        req = req.override(state=update)
        with pytest.raises(ValueError, match="重新选择"):
            await capture(req)
        assert {item["path"] for item in update["skills_metadata"]} == {f"/skills/{package_path(value)}"}
        assert middleware.before_agent({}, Runtime(), {}) == update
    finally:
        frozen.close()


def test_local_package_and_plugin_keep_disjoint_original_bytes(tmp_path):
    plugin, raw = plugin_skill()
    name = plugin["sourceIdentity"]["sourceId"]
    registry = SkillRuntimeRegistry(tmp_path)
    value = snapshot()
    value["skills"] = [local_package_with_nested_skill(name, "sample-skill"), plugin]
    registry.publish(SkillHostSnapshotV1.model_validate(value))

    combined = registry.make_run_snapshot()
    try:
        assert (combined.root / package_path(value)).parent.joinpath("sample-skill/SKILL.md").read_bytes().endswith(b"IMPORTED_NESTED\n")
        assert (combined.root / ".plugin-sources" / name / "sample-skill/SKILL.md").read_bytes() == raw
        assert set(combined.discovery_sources) == {"/skills/", f"/skills/.plugin-sources/{name}/", f"/skills/.plugin-sources/{value['skills'][0]['sourceIdentity']['sourceId']}/"}
    finally:
        combined.close()
    value.update(revision=2, skills=value["skills"][:1])
    registry.publish(SkillHostSnapshotV1.model_validate(value))
    frozen = registry.make_run_snapshot()
    try:
        assert (frozen.root / package_path(value)).parent.joinpath("sample-skill/SKILL.md").read_bytes().endswith(b"IMPORTED_NESTED\n")
    finally:
        frozen.close()


def test_plugin_disable_preserves_local_package_and_original_bytes(tmp_path):
    registry = SkillRuntimeRegistry(tmp_path)
    value = snapshot()
    plugin, raw = plugin_skill()
    value["skills"].append(plugin)
    registry.publish(SkillHostSnapshotV1.model_validate(value))

    frozen = registry.make_run_snapshot()
    plugin_path = frozen.root / ".plugin-sources" / plugin["sourceIdentity"]["sourceId"] / "sample-skill/SKILL.md"
    assert plugin_path.read_bytes() == raw
    value.update(revision=2, skills=value["skills"][:1])
    registry.publish(SkillHostSnapshotV1.model_validate(value))
    latest = registry.make_run_snapshot()
    try:
        assert plugin_path.read_bytes() == raw
        assert (latest.root / package_path(value)).is_file()
        assert not (latest.root / ".plugin-sources" / plugin["sourceIdentity"]["sourceId"]).exists()
    finally:
        latest.close()
        frozen.close()


@pytest.mark.asyncio
async def test_same_name_skills_use_source_identity_with_official_discovery(tmp_path):
    registry = SkillRuntimeRegistry(tmp_path)
    value = snapshot()
    plugin, raw = plugin_skill()
    value["skills"].append(plugin)
    registry.publish(SkillHostSnapshotV1.model_validate(value))

    frozen = registry.make_run_snapshot()
    try:
        backend = CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(root_dir=frozen.root, virtual_mode=True)})
        middleware = RefreshingSkillsMiddleware(backend=backend, sources=frozen.discovery_sources)
        sync = middleware.before_agent({}, Runtime(), {})
        asynchronous = await middleware.abefore_agent({}, Runtime(), {})
        assert sync == asynchronous
        assert {item["path"] for item in sync["skills_metadata"]} == {
            f"/skills/{package_path(value)}",
            f"/skills/.plugin-sources/{plugin['sourceIdentity']['sourceId']}/sample-skill/SKILL.md",
        }
        assert sync["skills_load_errors"] == []
        assert all(item["name"] == "sample-skill" for item in sync["skills_metadata"])
    finally:
        frozen.close()


@pytest.mark.asyncio
async def test_paused_scope_keeps_same_skill_content_through_official_resume(tmp_path):
    from deepagents import create_deep_agent
    from langchain.agents.middleware import wrap_model_call
    from langchain_core.language_models.fake_chat_models import FakeMessagesListChatModel
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
    from langchain_core.tools import tool
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.types import Command, interrupt
    from app.agent.params.middleware.factory import create_composer_reference_middleware
    from app.agent.plugin_runtime.catalog import PluginToolCatalog

    class BoundModel(FakeMessagesListChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    @tool
    def pause() -> str:
        """Pause the deterministic task for approval."""
        return str(interrupt("approve"))

    registry = SkillRuntimeRegistry(tmp_path)
    value = snapshot()
    plugin, raw = plugin_skill()
    value["skills"].append(plugin)
    registry.publish(SkillHostSnapshotV1.model_validate(value))

    frozen = registry.make_run_snapshot()
    imported_path = f"/skills/{package_path(value)}"
    plugin_path = f"/skills/.plugin-sources/{plugin['sourceIdentity']['sourceId']}/sample-skill/SKILL.md"
    backend = CompositeBackend(default=StateBackend(), routes={"/skills/": FilesystemBackend(root_dir=frozen.root, virtual_mode=True)})
    seen = []

    @wrap_model_call
    async def observe(request, handler):
        seen.append(request)
        return await handler(request)

    graph = create_deep_agent(model=BoundModel(responses=[
        AIMessage(content="", tool_calls=[{"id": "approval", "name": "pause", "args": {}}]),
        AIMessage(content="", tool_calls=[{"id": "imported", "name": "read_file", "args": {"file_path": imported_path}},
            {"id": "plugin", "name": "read_file", "args": {"file_path": plugin_path}}]), AIMessage(content="done")]),
        tools=[pause], backend=backend, skills=["/skills/"], checkpointer=InMemorySaver(),
        middleware=[RefreshingSkillsMiddleware(backend=backend, sources=frozen.discovery_sources),
            create_composer_reference_middleware(plugin_catalog=PluginToolCatalog()), observe])
    config = {"configurable": {"thread_id": "plugin-skill-resume"}}
    try:
        paused = await graph.ainvoke({"messages": [HumanMessage(content=f":skill[plugin]{{name={plugin['id']}}} :skill[imported]{{name={value['skills'][0]['id']}}}") ]}, config)
        assert paused["__interrupt__"]
        value.update(revision=2, skills=value["skills"][:1])
        registry.publish(SkillHostSnapshotV1.model_validate(value))
        latest = registry.make_run_snapshot()
        try:
            assert not (latest.root / ".plugin-sources" / plugin["sourceIdentity"]["sourceId"]).exists()
            result = await graph.ainvoke(Command(resume="approved"), config)
            reads = {message.tool_call_id: str(message.content) for message in result["messages"] if isinstance(message, ToolMessage)}
            assert "PLUGIN_BODY" in reads["plugin"] and "# Sample" in reads["imported"]
            assert "PLUGIN_BODY" not in reads["imported"]
            assert (frozen.root / ".plugin-sources" / plugin["sourceIdentity"]["sourceId"] / "sample-skill/SKILL.md").read_bytes() == raw
            assert all({item["path"] for item in request.state["skills_metadata"]} == {imported_path, plugin_path} for request in seen)
            assert all(imported_path in str(request.system_message.content) and plugin_path in str(request.system_message.content) for request in seen)
            assert "PLUGIN_BODY" not in str(seen[0].system_message.content)
        finally:
            latest.close()
    finally:
        frozen.close()


@pytest.mark.parametrize("failure", ["write", "fsync"])
def test_partial_snapshot_write_failure_removes_candidate_root(tmp_path, monkeypatch, failure):
    from app.agent.params.skills import registry as module
    registry = SkillRuntimeRegistry(tmp_path)
    value = snapshot()
    skill = value["skills"][0]
    extra = b"A second file after SKILL.md"
    digest = lambda data: "sha256:" + hashlib.sha256(data).hexdigest()
    skill["files"].append({"relativePath": "references/check.md", "digest": digest(extra), "contentBase64": base64.b64encode(extra).decode()})
    inventory = [{"relativePath": file["relativePath"], "sha256": file["digest"],
        "sizeBytes": len(base64.b64decode(file["contentBase64"]))} for file in skill["files"]]
    skill["digest"] = digest(json.dumps(inventory, separators=(",", ":")).encode())
    skill["sourceIdentity"]["contentDigest"] = skill["digest"]
    registry.publish(SkillHostSnapshotV1.model_validate(value))

    original = Path.open
    original_sync = module.os.fsync
    writes, syncs = 0, 0

    def fail_write(path, mode="r", *args, **kwargs):
        nonlocal writes
        if mode == "xb":
            writes += 1
            if failure == "write" and writes == 2:
                raise OSError("fixture disk write failed")
        return original(path, mode, *args, **kwargs)

    def fail_sync(fd):
        nonlocal syncs
        syncs += 1
        if failure == "fsync" and syncs == 2:
            raise OSError("fixture disk fsync failed")
        original_sync(fd)

    monkeypatch.setattr(Path, "open", fail_write)
    monkeypatch.setattr(module.os, "fsync", fail_sync)
    with pytest.raises(OSError, match="fixture disk"):
        registry.make_run_snapshot()
    assert list((tmp_path / "run-snapshots").iterdir()) == []
    assert writes == 2


def test_published_source_does_not_alias_mutable_host_model(tmp_path):
    registry = SkillRuntimeRegistry(tmp_path)
    value = snapshot()
    plugin, raw = plugin_skill()
    value["skills"] = [plugin]
    model = SkillHostSnapshotV1.model_validate(value)
    registry.publish(model)
    model.skills[0].source_identity.source_id = "spoofed"
    frozen = registry.make_run_snapshot()
    try:
        assert (frozen.root / ".plugin-sources" / plugin["sourceIdentity"]["sourceId"] / "sample-skill/SKILL.md").read_bytes() == raw
        assert not (frozen.root / "spoofed").exists()
    finally:
        frozen.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("mode", ["metadata-only", "missing-key", "disconnected", "all-disabled", "pending"])
async def test_enabled_ordinary_configuration_freezes_without_forging_callable(tmp_path, monkeypatch, mode):
    from contextlib import asynccontextmanager
    from types import SimpleNamespace
    from uuid import uuid4
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition
    from app.agent.plugin_runtime.preferences import StablePreferenceSnapshot
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1, HostSnapshotV2, ToolPreferenceV2
    from tests.agent.test_plugin_contract_schema import publication, snapshot as host_snapshot

    composition = PluginRuntimeComposition()
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    skill_registry = SkillRuntimeRegistry(tmp_path)
    skill_registry.publish(SkillHostSnapshotV1.model_validate(snapshot()))

    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", lambda: skill_registry)
    value = publication()
    value["configuration"]["ordinarySchema"]["properties"] = {"units": {"type": "string"}}
    value["configuration"]["values"] = {"units": "mm"}
    if mode == "metadata-only":
        from app.agent.plugin_runtime.discovery import canonical_digest
        value["tools"] = []
        value["toolCatalogDigest"] = canonical_digest({"normalizationVersion": 1, "tools": []})
    if mode == "missing-key":
        value["configuration"]["secretSlots"][0]["configured"] = False
    if mode == "pending":
        value["configuration"]["pendingApply"] = True
    published = InstalledPluginPublicationV1.model_validate(value)
    await composition.registry.publish(published)
    host = host_snapshot()
    host["connectors"] = []
    resource = composition.registry.resource(published).model_dump()
    host["installations"][0]["resource"] = resource
    host["executionObservations"] = []
    await composition.registry.replace(HostSnapshotV2.model_validate(host))

    @asynccontextmanager
    async def preferences():
        async def read(identity, preview):
            return StablePreferenceSnapshot(identity=identity, revision=1, tools=[
                ToolPreferenceV2(nativeToolName=tool.name, semanticFingerprint=tool.semanticFingerprint,
                    permission="disabled" if mode == "all-disabled" else "ask") for tool in published.tools])
        yield SimpleNamespace(read=read)

    monkeypatch.setattr(run_scope, "public_preferences", preferences)
    thread = uuid4()
    scope = await run_scope.capture_logical_scope(thread, uuid4())
    try:
        assert len(scope.configurations) == 1
        assert scope.configurations[0].values == {"units": "mm"}
        with pytest.raises(TypeError):
            scope.configurations[0].values["units"] = "m"
        assert scope.configurations[0].configuration_revision == 1
        assert scope._plugins == ()
        async with run_scope.borrow_logical_catalog(scope) as catalog:
            assert not catalog.tools_by_adapter_name
        other = await run_scope.capture_logical_scope(uuid4(), uuid4())
        try:
            await run_scope.release_logical_scope(scope.reference, thread)
            assert not scope.skills.root.exists()
            assert (other.skills.root / package_path(snapshot())).read_bytes().endswith(b"# Sample\n")
            assert composition.registry._scope_assets[other.reference]
        finally:
            await run_scope.release_logical_scope(other.reference, other.thread_id)
    finally:
        if scope.reference in composition.logical_scopes:
            await run_scope.release_logical_scope(scope.reference, thread)


@pytest.mark.asyncio
@pytest.mark.parametrize("action,expected", [("update", "busy"), ("uninstall", "busy"),
    ("purge", "busy"), ("activate", "busy"), ("configure", "granted")])
async def test_static_scope_pins_are_action_specific(action, expected):
    from uuid import uuid4
    from app.agent.plugin_runtime.registry import PluginRegistry
    from app.agent.plugin_runtime.types import HostSnapshotV2, InstalledPluginPublicationV1, MaintenanceRequestV1
    from tests.agent.test_plugin_contract_schema import publication, snapshot as host_snapshot
    registry = PluginRegistry()
    await registry.publish(InstalledPluginPublicationV1.model_validate(publication()))
    host = host_snapshot()
    host["connectors"] = []
    host["executionObservations"] = []
    host["installations"][0]["generation"] = 0
    await registry.replace(HostSnapshotV2.model_validate(host))
    generation, revision, previews = await registry.capture_candidates()
    threads = [str(uuid4()), str(uuid4())]
    for i, thread in enumerate(threads):
        await registry.pin_inputs(thread, f"scope-{i}", generation, revision, [], expected_previews=previews)
    request = MaintenanceRequestV1(operationId=str(uuid4()), resource=registry.resource(previews[0].publication),
        expectedRevision=revision, action=action)
    result = await registry.begin_maintenance(request)
    assert result.status == expected
    if expected == "busy":
        assert set(result.threadIds) == set(threads)
        await registry.release_scope("scope-0")
        assert (await registry.begin_maintenance(request)).threadIds == [threads[1]]
        await registry.release_scope("scope-1")
        assert (await registry.begin_maintenance(request)).status == "granted"


def test_software_verification_is_not_a_maintenance_action():
    from uuid import uuid4
    from pydantic import ValidationError
    from app.agent.plugin_runtime.types import MaintenanceRequestV1
    from tests.agent.test_plugin_contract_schema import resource

    with pytest.raises(ValidationError, match="action"):
        MaintenanceRequestV1.model_validate({
            "operationId": str(uuid4()),
            "resource": resource(),
            "expectedRevision": 1,
            "action": "verify",
        })


@pytest.mark.asyncio
async def test_failed_skill_cleanup_retains_scope_pins_and_retries_exact_root(monkeypatch, tmp_path):
    from dataclasses import replace
    from types import SimpleNamespace
    from uuid import uuid4
    from app.agent.plugin_runtime import run_scope
    from app.agent.params.skills.registry import SkillRunSnapshot
    from tests.integration.test_plugin_maintenance_race import terminal_fixture
    composition, original_scope, _ = await terminal_fixture(monkeypatch)
    skills = SkillRuntimeRegistry(tmp_path).make_run_snapshot()
    scope = replace(original_scope, skills=skills)
    composition.logical_scopes[scope.reference] = scope
    other = SimpleNamespace(reference="ps_other", thread_id=uuid4(), _plugins=())
    await composition.registry.acquire_scope(other)
    original_close = SkillRunSnapshot.close
    closed = []

    def flaky_close(snapshot):
        closed.append(snapshot.root)
        if len(closed) == 1:
            raise OSError("fixture cleanup failed")
        original_close(snapshot)

    monkeypatch.setattr(SkillRunSnapshot, "close", flaky_close)
    assert await run_scope.settle_logical_scope(scope.reference) == "unverifiable"
    assert composition.logical_scopes[scope.reference] is scope
    assert scope.reference in composition.registry._scopes
    assert skills.root.exists()
    with pytest.raises(run_scope.PluginRuntimeError, match="scopeUnavailable"):
        await composition.registry.register_admission(scope.reference)
    with pytest.raises(run_scope.PluginRuntimeError, match="scopeUnavailable"):
        async with run_scope.borrow_logical_catalog(scope):
            pytest.fail("closing scope cannot borrow even an empty catalog")
    assert await run_scope.settle_logical_scope(scope.reference) == "released"
    assert closed == [skills.root, skills.root]
    assert not skills.root.exists()
    assert scope.reference not in composition.registry._scopes
    assert other.reference in composition.registry._scopes


@pytest.mark.asyncio
async def test_terminal_proof_marks_closing_before_blocking_cleanup(monkeypatch, tmp_path):
    import asyncio
    from dataclasses import replace
    from threading import Event
    from app.agent.plugin_runtime import run_scope
    from app.agent.params.skills.registry import SkillRunSnapshot
    from tests.integration.test_plugin_maintenance_race import terminal_fixture
    composition, original_scope, _ = await terminal_fixture(monkeypatch, with_plugin=True)
    skills = SkillRuntimeRegistry(tmp_path).make_run_snapshot()
    scope = replace(original_scope, skills=skills)
    composition.logical_scopes[scope.reference] = scope
    entered, proceed = Event(), Event()
    original_close = SkillRunSnapshot.close
    closes = []

    def blocked_close(snapshot):
        closes.append(snapshot.root)
        entered.set()
        assert proceed.wait(10)
        original_close(snapshot)

    monkeypatch.setattr(SkillRunSnapshot, "close", blocked_close)
    task = asyncio.create_task(run_scope.settle_logical_scope(scope.reference))
    retry = None
    try:
        assert await asyncio.to_thread(entered.wait, 10)
        assert scope.reference in composition.registry._scopes
        with pytest.raises(run_scope.PluginRuntimeError, match="scopeUnavailable"):
            await composition.registry.register_admission(scope.reference)
        with pytest.raises(run_scope.PluginRuntimeError, match="scopeUnavailable"):
            async with run_scope.borrow_logical_catalog(scope):
                pytest.fail("closing scope cannot borrow a callable catalog")
        with pytest.raises(run_scope.PluginRuntimeError, match="scopeUnavailable"):
            async with composition.registry.admit_scope(scope._plugins[0].descriptor, scope_ref=scope.reference):
                pytest.fail("closing scope cannot admit an engineering call")
        retry = asyncio.create_task(run_scope.settle_logical_scope(scope.reference))
        await asyncio.sleep(0)
    finally:
        proceed.set()
        assert await task == "released"
        if retry is not None:
            assert await retry == "released"
    assert closes == [skills.root]


@pytest.mark.asyncio
async def test_failed_partial_capture_cleanup_retains_static_pin_and_owned_path(monkeypatch, tmp_path):
    from contextlib import asynccontextmanager
    from uuid import uuid4
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition
    from app.agent.params.skills import registry as skill_module
    from tests.integration.test_plugin_maintenance_race import ready_registry, maintenance
    registry, host = await ready_registry()
    composition = PluginRuntimeComposition()
    composition.registry = registry
    skills = SkillRuntimeRegistry(tmp_path)
    skills.publish(SkillHostSnapshotV1.model_validate(snapshot()))

    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", lambda: skills)

    @asynccontextmanager
    async def acquire(thread, logical, *, scope_ref):
        generation, revision, previews = await registry.capture_candidates()
        await registry.pin_inputs(thread, scope_ref, generation, revision, [], expected_previews=previews)
        try:
            yield run_scope.CapturedScopeInputs((), skill_sources=skills.plugin_sources([]))
        finally:
            await registry.release_scope(scope_ref)

    composition.capture_scope_inputs = acquire
    original_open, original_remove = Path.open, skill_module.shutil.rmtree
    fail = True

    def fail_write(path, mode="r", *args, **kwargs):
        if fail and mode == "xb":
            raise OSError("fixture write failed")
        return original_open(path, mode, *args, **kwargs)

    def fail_remove(path):
        if fail:
            raise OSError("fixture cleanup failed")
        return original_remove(path)

    monkeypatch.setattr(Path, "open", fail_write)
    monkeypatch.setattr(skill_module.shutil, "rmtree", fail_remove)
    with pytest.raises(OSError, match="fixture cleanup"):
        await run_scope.capture_logical_scope(uuid4(), uuid4())
    assert len(composition.logical_scopes) == 1
    retained = next(iter(composition.logical_scopes.values()))
    assert retained.skills.root.exists()
    request = maintenance(registry, host.connectors[0]).model_copy(update={"action": "update"})
    assert (await registry.begin_maintenance(request)).status == "busy"
    fail = False
    assert await run_scope.settle_logical_scope(retained.reference) == "released"
    assert not retained.skills.root.exists()
    assert (await registry.begin_maintenance(request)).status == "granted"


def test_plugin_source_requires_exact_enabled_release_and_snapshot_bytes(tmp_path):
    from app.agent.params.skills.registry import SkillRuntimeError
    from app.agent.plugin_runtime.types import InstalledPluginPublicationV1, VerifiedToolPreviewV1
    from tests.agent.test_plugin_contract_schema import publication
    registry = SkillRuntimeRegistry(tmp_path)
    plugin, _ = plugin_skill()
    value = snapshot()
    value["skills"] = [plugin]
    registry.publish(SkillHostSnapshotV1.model_validate(value))
    preview = VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate(publication()))
    sources = registry.plugin_sources((preview,))
    assert len(sources) == 1
    changed = publication()
    changed["pluginVersion"] = "0.2.0"
    with pytest.raises(SkillRuntimeError, match="sourceUnavailable"):
        registry.plugin_sources((VerifiedToolPreviewV1(InstalledPluginPublicationV1.model_validate(changed)),))
    value.update(revision=2, skills=[])
    registry.publish(SkillHostSnapshotV1.model_validate(value))
    with pytest.raises(SkillRuntimeError, match="sourceUnavailable"):
        registry.make_run_snapshot(sources)
    assert registry.plugin_sources(()) == ()


@pytest.mark.asyncio
async def test_capture_double_cancel_during_registry_lock_keeps_cleanup_owned(monkeypatch, tmp_path):
    import asyncio
    from contextlib import asynccontextmanager
    from threading import Event
    from uuid import uuid4
    from app.agent.plugin_runtime import run_scope
    from app.agent.plugin_runtime.composition import PluginRuntimeComposition
    from tests.integration.test_plugin_maintenance_race import ready_registry
    registry, _ = await ready_registry()
    composition = PluginRuntimeComposition()
    composition.registry = registry
    skills = SkillRuntimeRegistry(tmp_path)
    entered, proceed, created = Event(), Event(), Event()
    original = skills.make_run_snapshot

    def delayed():
        entered.set()
        assert proceed.wait(10)
        snapshot = original()
        created.set()
        return snapshot

    monkeypatch.setattr(skills, "make_run_snapshot", delayed)
    monkeypatch.setattr(run_scope, "get_plugin_runtime_composition", lambda: composition)
    monkeypatch.setattr(run_scope, "get_skill_runtime_registry", lambda: skills)

    @asynccontextmanager
    async def acquire(thread, logical, *, scope_ref):
        generation, revision, previews = await registry.capture_candidates()
        await registry.pin_inputs(thread, scope_ref, generation, revision, [], expected_previews=previews)
        try:
            yield run_scope.CapturedScopeInputs(())
        finally:
            await registry.release_scope(scope_ref)

    composition.capture_scope_inputs = acquire
    task = asyncio.create_task(run_scope.capture_logical_scope(uuid4(), uuid4()))
    try:
        assert await asyncio.to_thread(entered.wait, 10)
        task.cancel()
        async with registry.lock:
            proceed.set()
            assert await asyncio.to_thread(created.wait, 10)
            await asyncio.sleep(0.02)
            task.cancel()
            await asyncio.sleep(0)
        with pytest.raises(asyncio.CancelledError):
            await task
        assert list((tmp_path / "run-snapshots").iterdir()) == []
        assert not composition.logical_scopes
        assert not registry._scopes
    finally:
        proceed.set()
