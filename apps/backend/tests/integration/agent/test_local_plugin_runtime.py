import json
from dataclasses import replace
from types import SimpleNamespace
from zipfile import ZipFile, ZipInfo

import httpx
import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from starlette.applications import Starlette

from src.agent.plugins.configuration.package_settings import PackageSettings
from src.agent.plugins.configuration.service import PreferenceService
from src.agent.plugins.install.commit import InstallCommitter
from src.agent.plugins.install.stage import stage_archive
from src.agent.plugins.marketplace import MarketIndex
from src.agent.plugins.package.manifest import MarketRelease
from src.agent.plugins.package.trust import (
    PublisherTrust,
    canonical_bytes,
    digest,
    verify_signature,
)
from src.agent.plugins.service import PluginRuntime
from src.agent.plugins.store.installed import InstalledStore
from src.agent.plugins.store.layout import PluginLayout
from src.interfaces.langgraph.routes.plugin_management import routes


def test_package_settings_exclude_secrets_and_reject_stale_revisions(tmp_path):
    settings = PackageSettings()
    schema = settings.ordinary_schema({"properties": {
        "instance": {"type": "string", "enum": ["default", "test"]},
        "key": {"type": "string", "writeOnly": True, "format": "password"},
    }, "required": ["instance", "key"]}, {"key"})
    with pytest.raises(ValueError, match="invalidConfiguration"):
        settings.save(tmp_path, schema, {"instance": "test", "key": "fixture"}, 0)
    assert settings.save(tmp_path, schema, {"instance": "test"}, 0) == 1
    with pytest.raises(ValueError, match="configurationConflict"):
        settings.save(tmp_path, schema, {"instance": "default"}, 0)
    assert PackageSettings().read(tmp_path, schema) == (1, {"instance": "test"})


def test_saved_configuration_reaches_setup_and_stdio_without_credential_fields(tmp_path, monkeypatch):
    from src.agent.plugins.install import operations
    from src.agent.plugins.install.setup import SetupRequest
    from src.agent.plugins.mcp import installed

    runtime = PluginRuntime(tmp_path)
    release = MarketRelease("official", "example", "1.0.0", 1, digest(b"fixture"), "https://example.com/fixture.zip")
    native = "io.github.xiaoyugan666.native"
    metadata = SimpleNamespace(root=tmp_path, files={"runtime.exe": digest(b"fixture")}, manifest={
        "extensions": {
            native: {"configurationSchemaPath": "configuration.schema.json", "secretSlots": [{"fieldId": "key"}]},
            "ai.opendesign.desktop": {
                "setup": {"command": "runtime.exe", "credentialSlots": {"diagnose": "key"}},
                "credentialEnvironment": {"test": {"PLUGIN_TEST_KEY": "key"}},
            },
        },
    }, read=lambda _: canonical_bytes({"type": "object", "properties": {
        "port": {"type": "integer", "minimum": 1, "maximum": 65535},
        "key": {"type": "string"}, "oldPassword": {"type": "string", "format": "password"},
    }}))
    data = runtime.layout.package_data(release)
    runtime.package_settings.save(data, runtime.package_settings.ordinary_schema(
        runtime.package_settings.schema(metadata), {"key"},
    ), {"port": 9100}, 0)
    # Project only fields in the active signed schema, even after schema changes.
    state = data / "configuration.json"
    state.write_text(json.dumps({"revision": 1, "values": {
        "port": 9100, "key": "old", "oldPassword": "old", "removed": 123,
    }}), encoding="utf-8")
    monkeypatch.setattr(operations, "installed_metadata", lambda *_: metadata)
    monkeypatch.setattr(operations, "read_slot", lambda *_: b"fixture")
    monkeypatch.setattr(installed, "read_slot", lambda *_: b"fixture")
    monkeypatch.setattr(operations, "run_setup_step", lambda _, **kwargs: kwargs)
    setup = runtime.operations._invoke(SimpleNamespace(release=release), SetupRequest("op", "exec", "1.0.0", "diagnose"))
    env = installed._stdio_environment(runtime.layout, release, metadata, "test", runtime.package_settings)
    assert json.loads(setup["configuration"]) == json.loads(env["PLUGIN_CONFIGURATION"]) == {"port": 9100}
    assert setup["secret"] == b"fixture" and env["PLUGIN_TEST_KEY"] == "fixture"
    metadata.manifest["extensions"]["ai.opendesign.desktop"]["credentialEnvironment"]["test"] = {
        "PLUGIN_CONFIGURATION": "key",
    }
    with pytest.raises(ValueError, match="invalidCredentialEnvironment"):
        installed._stdio_environment(runtime.layout, release, metadata, "test", runtime.package_settings)


@pytest.mark.asyncio
async def test_settings_actions_accept_only_signed_commands_and_project_public_status(tmp_path, monkeypatch):
    from src.agent.plugins.install import operations

    runtime = PluginRuntime(tmp_path)
    manager = runtime.operations
    release = MarketRelease("official", "example", "1.0.0", 1, digest(b"fixture"), "https://example.com/fixture.zip")
    runtime.installed.record(release, 0)
    declaration = {
        "connectionLabel": "连接", "commandsLabel": "原生命令", "statusAction": "status",
        "fields": [{"id": "port", "label": "端口"}],
        "commands": [{"id": "start", "label": "启动", "arguments": [
            {"id": "port", "label": "Port", "type": "integer", "default": 0, "minimum": 0, "maximum": 65535},
        ]}],
    }
    metadata = SimpleNamespace(manifest={"extensions": {"ai.opendesign.desktop": {"setup": {"settings": declaration}}}})
    monkeypatch.setattr(operations, "installed_metadata", lambda *_: metadata)
    invocations = []

    def invoke(_, request, **kwargs):
        invocations.append(request.payload())
        if request.settings_action == "status":
            return {"type": "completed", "items": [{"id": "opaque", "label": "Test", "fields": {"port": 1999, "private": "hidden"}}]}
        return {"type": "completed", "output": "Started.", "private": "hidden"}

    monkeypatch.setattr(manager, "_invoke", invoke)
    monkeypatch.setenv("AGENT_SERVER_URL", "http://localhost:9000")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "test-ui")
    app = Starlette(routes=routes)
    app.state.local_plugin_runtime = runtime
    path = "/plugin-runtime/packages/example/settings-actions"
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:9000",
                                     headers={"authorization": "Bearer test-ui"}) as client:
            status = await client.post(path, json={"action": "status"})
            assert status.json()["items"][0]["fields"] == {"port": 1999}
            assert (await client.post(path, json={"action": "uninstall", "instanceId": "opaque"})).status_code == 409
            assert (await client.post(path, json={"action": "start", "instanceId": "opaque", "arguments": {"port": True}})).status_code == 409
            command = await client.post(path, json={"action": "start", "instanceId": "opaque"})
            assert command.json()["output"] == "Started."
            assert "private" not in command.json()
            assert len(invocations) == 2
            assert invocations[-1]["stepId"] == "settings-action"
            assert invocations[-1]["arguments"] == {"instanceId": "opaque", "port": 0}
    finally:
        await runtime.close()


def test_reject_invalid_market_release_before_commit(tmp_path):
    with pytest.raises(ValueError, match="invalidSignature"):
        verify_signature(bytes(32).hex(), {"sequence": 1}, bytes(64).hex())
    archive = tmp_path / "unsafe.zip"
    with ZipFile(archive, "w") as bundle:
        bundle.writestr("../outside", b"forbidden")
    release = MarketRelease("official", "example", "1.0.0", 1, digest(archive.read_bytes()), "https://example.com/archive.zip")
    with pytest.raises(ValueError, match="invalidPackagePath"):
        stage_archive(PluginLayout(tmp_path), release, archive, {"../outside": digest(b"forbidden")})
    assert not (tmp_path / "outside").exists()


@pytest.mark.asyncio
async def test_management_routes_require_role_and_status_is_read_only(tmp_path, monkeypatch):
    from importlib import import_module

    mcp_status = import_module("src.interfaces.langgraph.routes.plugin_management.mcp_status")

    async def valid_thread(_):
        return None

    monkeypatch.setattr(mcp_status, "_validate_thread", valid_thread)
    app = Starlette(routes=routes)
    runtime = PluginRuntime(tmp_path)
    app.state.local_plugin_runtime = runtime
    monkeypatch.setenv("AGENT_SERVER_URL", "http://localhost:9000")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "test-ui")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "test-native")
    thread = "aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa"
    path = f"/plugin-runtime/threads/{thread}/mcp"
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:9000") as client:
        assert (await client.get(path)).status_code == 400
        assert (await client.get(path, headers={"authorization": "Bearer test-native"})).status_code == 403
        response = await client.get(path, headers={"authorization": "Bearer test-ui"})
        assert response.status_code == 200 and response.json() == {"servers": []}
        assert runtime.sessions.threads == {}
        assert (await client.post("/plugin-runtime/packages/example/credential-slots/key/validate",
                                  headers={"authorization": "Bearer test-ui"})).status_code == 403
    await runtime.close()


def test_reject_archive_reparse_point(tmp_path):
    archive = tmp_path / "reparse.zip"
    entry = ZipInfo("plugin.json")
    entry.create_system = 0
    entry.external_attr = 0x400
    with ZipFile(archive, "w") as bundle:
        bundle.writestr(entry, b"{}")
    release = MarketRelease(
        "official", "example", "1.0.0", 1,
        digest(archive.read_bytes()), "https://example.com/archive.zip",
    )
    with pytest.raises(ValueError, match="invalidPackagePath"):
        stage_archive(PluginLayout(tmp_path), release, archive, {"plugin.json": digest(b"{}")})


@pytest.mark.parametrize("size_offset", [0, 1])
def test_stage_signed_publisher_inventory(tmp_path, size_offset):
    manifest = canonical_bytes({
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": "example", "version": "1.0.0",
    })
    inventory = canonical_bytes({"schemaVersion": 1, "files": [{
        "path": "plugin.json", "byteLength": len(manifest) + size_offset,
        "sha256": digest(manifest),
    }]})
    archive = tmp_path / "signed.zip"
    with ZipFile(archive, "w") as bundle:
        bundle.writestr("plugin.json", manifest)
        bundle.writestr("files.json", inventory)
        bundle.writestr("release.json", b"{}")
    release = MarketRelease(
        "official", "example", "1.0.0", 1, digest(archive.read_bytes()),
        "https://example.com/archive.zip", files_digest=digest(inventory),
    )
    if size_offset:
        with pytest.raises(ValueError, match="invalidPackageInventory"):
            stage_archive(PluginLayout(tmp_path), release, archive)
    else:
        staged = stage_archive(PluginLayout(tmp_path), release, archive)
        assert (staged / "plugin.json").read_bytes() == manifest


def test_install_authorized_previous_release_without_rolling_back_market():
    old = MarketRelease("official", "example", "1.0.0", 1, digest(b"old"), "https://example.com/old.zip")
    new = replace(old, version="2.0.0", release_sequence=2, archive_digest=digest(b"new"))
    index = MarketIndex()
    index.replace(8, (old, new), {"example": "2.0.0"})
    assert index.select("example", "1.0.0") == old
    index.replace(9, (replace(old, revoked=True), new), {"example": "2.0.0"})
    with pytest.raises(ValueError, match="marketplaceSequenceRollback"):
        index.replace(8, (old, new), {"example": "2.0.0"})
    with pytest.raises(ValueError, match="releaseUnavailable"):
        index.select("example", "1.0.0")


def test_retry_initial_enable_respects_newer_preference(tmp_path, monkeypatch):
    layout = PluginLayout(tmp_path)
    preferences = PreferenceService(layout.root / "config.toml")
    committer = InstallCommitter(InstalledStore(layout), preferences)
    target = ("plugin", "official", "example")
    preferences.save_preference(target, False, 0)
    monkeypatch.setattr(preferences.store, "write", lambda *_: pytest.fail("unexpected write"))
    assert committer.retry_initial_enable(target, observed_version=0) is None
    assert preferences.read().values[target] is False


def test_market_signature_expiry_and_persisted_rollback(tmp_path):
    key = Ed25519PrivateKey.generate()
    identity = "github:example/official"
    trust = PublisherTrust({"publishers": {"test": {
        "publicKey": key.public_key().public_bytes_raw().hex(),
        "scope": {"repositoryIdentity": identity, "releasePackages": ["example"],
                  "marketplacePackages": ["example"]},
    }}})

    def sign(value):
        return {**value, "signature": key.sign(canonical_bytes({
            "signatureSchemaVersion": 1, **value
        })).hex()}

    release = sign({
        "packageId": "example", "pluginVersion": "1.0.0", "releaseSequence": 1,
        "archiveDigest": digest(b"archive"), "archiveUrl": "https://example.com/archive.zip",
        "filesDigest": digest(b"files"), "publisherKeyId": "test",
    })

    def snapshot(sequence):
        return canonical_bytes(sign({
            "marketplaceSchemaVersion": 2, "repositoryIdentity": identity,
            "marketplace": "official", "sequence": sequence,
            "notBefore": 10, "expiresAt": 30, "recommended": {"example": "1.0.0"},
            "releases": [release], "publisherKeyId": "test",
        }))

    path = tmp_path / "market-history.json"
    index = MarketIndex(path)
    index.refresh(snapshot(2), trust, 20)
    restarted = MarketIndex(path)
    with pytest.raises(ValueError, match="marketplaceSequenceRollback"):
        restarted.refresh(snapshot(1), trust, 20)
    with pytest.raises(ValueError, match="marketplaceExpired"):
        restarted.refresh(snapshot(2), trust, 30)
    restarted.refresh(snapshot(2), trust, 20)
    assert restarted.select("example", now=20).version == "1.0.0"
    with pytest.raises(ValueError, match="marketplaceExpired"):
        restarted.select("example", now=30)


def test_recover_files_after_install_record_write_failed(tmp_path, monkeypatch):
    layout = PluginLayout(tmp_path)
    preferences = PreferenceService(layout.root / "config.toml")
    installed = InstalledStore(layout)
    release = MarketRelease("official", "example", "1.0.0", 1, digest(b"archive"), "https://example.com/archive.zip")
    staging = layout.transactions / "verified"
    staging.mkdir(parents=True)
    (staging / "plugin.json").write_text("{}", encoding="utf-8")
    with monkeypatch.context() as context:
        def fail(*_):
            raise OSError("record write")

        context.setattr(installed, "write", fail)
        with pytest.raises(OSError, match="record write"):
            InstallCommitter(installed, preferences).commit_files(release, staging)
    fresh = InstallCommitter(InstalledStore(layout), preferences)
    assert fresh.recover_committed_files(release).release == release
    assert preferences.read().version == 0

@pytest.mark.asyncio
async def test_market_refresh_and_install_start_allow_async_io(tmp_path, monkeypatch):
    from blockbuster import BlockBuster

    from src.agent.plugins import marketplace

    runtime = PluginRuntime(tmp_path)
    commit = "a" * 40
    release = MarketRelease("official", "example", "1.0.0", 1, digest(b"fixture"),
                            f"https://github.com/{marketplace._REPOSITORY}/releases/download/v1/example.zip")

    async def market_bytes(_, url):
        return canonical_bytes({"sha": commit}) if url.endswith("/main") else b"fixture"

    monkeypatch.setattr(marketplace.PublisherTrust, "verify_market", lambda *_: (SimpleNamespace(), ()))
    monkeypatch.setattr(marketplace, "_published_views", lambda *_: {})

    def accept_catalog(*_, **_options):
        runtime.market.replace(1, (release,), {"example": "1.0.0"})

    async def run_fixture(*_):
        return None

    monkeypatch.setattr(marketplace, "_market_bytes", market_bytes)
    monkeypatch.setattr(runtime.market, "refresh", accept_catalog)
    monkeypatch.setattr(runtime.operations, "_run", run_fixture)
    app = Starlette(routes=routes)
    app.state.local_plugin_runtime = runtime
    monkeypatch.setenv("AGENT_SERVER_URL", "http://localhost:9000")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "test-ui")
    guard = BlockBuster("src.agent")
    guard.activate()
    try:
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),
                                     base_url="http://localhost:9000",
                                     headers={"authorization": "Bearer test-ui"}) as client:
            assert (await client.post("/plugin-runtime/catalog/refresh")).status_code == 200
            response = await client.post("/plugin-runtime/packages/example/operations", json={"action": "install"})
            assert response.status_code == 200
            operation = response.json()
            catalog = await client.get("/plugin-runtime/catalog")
            restored = catalog.json()["packages"][0]["operation"]
            assert restored["id"] == operation["id"]
    finally:
        guard.deactivate()
        await runtime.close()


@pytest.mark.asyncio
@pytest.mark.parametrize("failed_attempts", [0, 1, 2])
async def test_archive_download_retries_after_transport_failure(tmp_path, monkeypatch, failed_attempts):
    from src.agent.plugins.install import download

    calls = []

    async def fetch(client, release, target, on_progress=None, *, segment_size=None):
        calls.append((client.trust_env, segment_size))
        assert release == "signed-release"
        assert target == tmp_path / "download.zip"
        if len(calls) <= failed_attempts:
            raise httpx.ReadError("connection dropped the download")

    monkeypatch.setattr(download, "download_archive", fetch)
    await download.download_official_archive("signed-release", tmp_path / "download.zip")
    assert calls == [(True, None), (False, None), (True, download._RECOVERY_RANGE_BYTES)][:failed_attempts + 1]


@pytest.mark.asyncio
async def test_archive_download_resumes_with_bounded_ranges(tmp_path):
    from src.agent.plugins.install import download
    from src.agent.plugins.package.manifest import MarketRelease

    data = b"authorized signed archive data"
    target = tmp_path / "download.zip"
    target.write_bytes(data[:3])
    release = MarketRelease(
        "official", "example", "1.0.0", 1, digest(data),
        "https://github.com/XIAOYUGAN666/opendesign-plugins/releases/download/v1/example.zip",
    )
    ranges = []

    def handle(request):
        if request.url.host == "github.com":
            return httpx.Response(302, headers={"Location": "https://release-assets.githubusercontent.com/example"})
        begin, end = map(int, request.headers["Range"].removeprefix("bytes=").split("-"))
        ranges.append((begin, end))
        end = min(end, len(data) - 1)
        return httpx.Response(206, headers={"Content-Range": f"bytes {begin}-{end}/{len(data)}"},
                              stream=httpx.ByteStream(data[begin:end + 1]))

    async with httpx.AsyncClient(transport=httpx.MockTransport(handle)) as client:
        await download.download_archive(client, release, target, segment_size=8)

    assert ranges == [(3, 10), (11, 18), (19, 26), (27, 34)]
    assert target.read_bytes() == data


@pytest.mark.asyncio
async def test_market_projects_signed_uninstalled_skill_without_fetching_archive(tmp_path, monkeypatch):
    from src.agent.plugins import marketplace
    from src.interfaces.langgraph.routes.plugin_management.catalog import _project

    repo = marketplace.OFFICIAL_REPOSITORY_IDENTITY
    package, version = "example", "1.0.0"
    key = Ed25519PrivateKey.generate()
    trust = PublisherTrust({"publishers": {"fixture": {
        "publicKey": key.public_key().public_bytes_raw().hex(),
        "scope": {"repositoryIdentity": repo, "marketplacePackages": [package], "releasePackages": [package]},
    }}})
    monkeypatch.setattr(PublisherTrust, "official", lambda: trust)

    def signed(payload):
        payload = {**payload, "publisherKeyId": "fixture"}
        return canonical_bytes({**payload, "signature": key.sign(
            canonical_bytes({"signatureSchemaVersion": 1, **payload}),
        ).hex()})

    from json import loads
    from time import time
    now = int(time())
    checksum = digest(b"fixture")
    binding = loads(signed({
        "packageId": package, "pluginVersion": version, "releaseSequence": 1,
        "archiveUrl": f"https://github.com/{marketplace._REPOSITORY}/releases/download/v1/example.zip",
        "archiveDigest": checksum, "filesDigest": checksum, "revoked": False,
    }))
    window = {"repositoryIdentity": repo, "sequence": 1, "notBefore": now - 1, "expiresAt": now + 60}
    runtime_snapshot = signed(dict(window, marketplaceSchemaVersion=2, marketplace="official",
                                   recommended={package: version}, releases=[binding]))
    manifest = canonical_bytes({"name": package, "version": version, "extensions": {
        "com.openai": {"interface": {"displayName": "Example Skill"}},
    }})
    discovery = canonical_bytes({"plugins": [{"name": package, "category": "Engineering Design"}]})
    published = signed(dict(window, marketplaceSha256=digest(discovery), releases=[], skillReleases=[{
        "release": {"packageId": package, "pluginVersion": version},
        "archive": {"sha256": checksum}, "revoked": False,
    }], views=[{"packageId": package, "sourcePath": "./published/example",
                "files": [{"path": "plugin.json", "sha256": digest(manifest)}]}]))
    def respond(request):
        path = request.url.path
        if path.endswith("/main"):
            return httpx.Response(200, json={"sha": "a" * 40})
        assert "/aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/" in path
        content = {
            "marketplace.agent.snapshot.json": runtime_snapshot,
            "marketplace.snapshot.json": published,
            "marketplace.json": discovery,
            "plugin.json": manifest,
        }[path.rsplit("/", 1)[-1]]
        return httpx.Response(200, content=content)

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as client:
        await marketplace.refresh_official_market(PluginRuntime(tmp_path).market, client, now)
    entry, = _project(PluginRuntime(tmp_path))["packages"]
    assert entry["kind"] == "skill"
    assert entry["interface"]["displayName"] == "Example Skill"
    assert entry["interface"]["category"] == "Engineering Design"
    assert "installedVersion" not in entry


@pytest.mark.asyncio
async def test_install_rejects_an_existing_package_without_scheduling_setup(tmp_path):
    runtime = PluginRuntime(tmp_path)
    release = MarketRelease("official", "example", "1.0.0", 1, digest(b"old"), "https://example.com/old.zip")
    runtime.market.replace(1, (release,), {"example": "1.0.0"})
    runtime.installed.record(release, 0)
    with pytest.raises(ValueError, match="pluginAlreadyInstalled"):
        await runtime.operations.start("example", "install", None)
    assert runtime.operations.tasks == {}


def test_preference_read_keeps_last_saved_snapshot_during_write(tmp_path, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    preferences = PreferenceService(tmp_path / "prefs.toml")
    target = ("plugin", "official", "example")
    entered, release = Event(), Event()
    write = preferences.store.write

    def slow_write(snapshot):
        entered.set()
        assert release.wait(5)
        write(snapshot)

    monkeypatch.setattr(preferences.store, "write", slow_write)
    with ThreadPoolExecutor(2) as workers:
        saving = workers.submit(preferences.save_preference, target, True, 0)
        try:
            assert entered.wait(5)
            assert workers.submit(preferences.read).result(timeout=0.5).version == 0
        finally:
            release.set()
        assert saving.result(timeout=5).version == preferences.read().version == 1


@pytest.mark.asyncio
async def test_child_connector_limit_survives_thread_refresh_and_preserves_parent_access(tmp_path):
    from src.agent.plugins.mcp.session_pool import ServerBinding

    allowed = ServerBinding("installation", "1", "geometry", "", "example@official")
    other = ServerBinding("other-install", "1", "other", "", "other@official")
    runtime = PluginRuntime(tmp_path, resolve_servers=lambda *_: (allowed, other))
    try:
        scope = await runtime.admit("child", connector_limit=frozenset({"installation.geometry"}))
        assert scope.allowed_bindings == {allowed}
        await runtime.refresh_thread("child")
        assert set(runtime.sessions.read_thread_status("child")) == {allowed}
        await runtime.admit("parent")
        assert set(runtime.sessions.read_thread_status("parent")) == {allowed, other}
        await runtime.admit("no-tools", connector_limit=frozenset())
        await runtime.refresh_thread("no-tools")
        assert not runtime.sessions.read_thread_status("no-tools")
    finally:
        await runtime.close()


@pytest.mark.asyncio
async def test_next_run_adopts_the_saved_configuration_version(tmp_path, monkeypatch):
    from importlib import import_module
    from types import SimpleNamespace

    runtime = PluginRuntime(tmp_path)
    release = MarketRelease("official", "example", "1.0.0", 1, digest(b"fixture"), "https://example.com/fixture.zip")
    runtime.installed.record(release, 0)
    runtime.resolve_servers = lambda *_: ()
    app = Starlette(routes=routes)
    app.state.local_plugin_runtime = runtime
    monkeypatch.setenv("AGENT_SERVER_URL", "http://localhost:9000")
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "test-ui")
    module = import_module("src.interfaces.langgraph.routes.plugin_management.configuration")
    monkeypatch.setattr(module, "installed_metadata", lambda *_: SimpleNamespace(manifest={}))
    try:
        previous = await runtime.admit("thread")
        target = ("plugin", "official", "example")
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://localhost:9000",
                                     headers={"authorization": "Bearer test-ui"}) as client:
            response = await client.patch("/plugin-runtime/packages/example/configuration", json={
                "target": list(target), "value": True, "expectedVersion": previous.configuration_version,
            })
        assert response.status_code == 200
        admitted = await runtime.admit("thread")
        assert admitted.configuration_version == response.json()["version"]
        assert admitted.preferences[target] is True
        assert target not in previous.preferences
    finally:
        await runtime.close()


@pytest.mark.asyncio
async def test_pause_and_discard_download_retains_installed_version(tmp_path, monkeypatch):
    import asyncio

    from src.agent.plugins.install import operations

    runtime = PluginRuntime(tmp_path)
    previous = MarketRelease("official", "example", "1.0.0", 1, digest(b"old"), "https://example.com/old")
    target = MarketRelease("official", "example", "2.0.0", 2, digest(b"new"), "https://example.com/new")
    installed = runtime.installed.record(previous, 0)
    runtime.market.replace(1, (previous, target), {"example": target.version})
    started = asyncio.Event()

    async def fetch(release, path, on_progress):
        assert release == target
        path.write_bytes(b"partial")
        started.set()
        try:
            await asyncio.Future()
        finally:
            path.unlink()

    monkeypatch.setattr(operations, "download_official_archive", fetch)
    record = await runtime.operations.start("example", "update", None)
    identity = record["id"]
    await started.wait()
    assert (await runtime.operations.cancel(identity))["state"] == "cancelled"
    await runtime.operations.discard(identity)
    await runtime.operations.tasks[identity]
    assert runtime.operations.read(identity)["state"] == "discarded"
    assert runtime.installed.read_available(previous) == installed
    assert not runtime.operations._path(identity).with_suffix(".zip").exists()
    await runtime.close()


@pytest.mark.asyncio
async def test_exit_after_setup_restores_previous_package_before_removing_target(tmp_path, monkeypatch):
    from src.agent.plugins.install.setup import SetupOperation

    runtime = PluginRuntime(tmp_path)
    previous = MarketRelease("official", "example", "1.0.0", 1, digest(b"old"), "https://example.com/old")
    target = MarketRelease("official", "example", "2.0.0", 2, digest(b"new"), "https://example.com/new")
    original = runtime.installed.record(previous, 0)
    runtime.layout.transactions.mkdir(parents=True)
    staged = runtime.layout.transactions / "staged"
    staged.mkdir()
    runtime.installations.commit_files(target, staged, setup_required=True)
    identity = "a" * 32
    setup_path = runtime.layout.transactions / "official" / "example" / f"{identity}.setup.json"
    setup = SetupOperation.open(setup_path, identity, target.version)
    setup.begin("prepare")
    record = {"id": identity, "action": "update", "stage": "prepare", "release": {
        field: getattr(target, field) for field in target.__dataclass_fields__
    }}
    runtime.operations._write(record, state="cancelled")
    restored = []

    def invoke(package, request):
        assert runtime.installed.read_available(previous) is None
        assert runtime.layout.package_cache(target).is_dir()
        restored.append((package, request.step_id))
        return {"type": "completed"}

    monkeypatch.setattr(runtime.operations, "_invoke", invoke)
    await runtime.operations.discard(identity)
    await runtime.operations.tasks[identity]
    assert restored == [(original, "prepare")]
    assert runtime.installed.read_available(previous) == original
    assert not runtime.layout.package_cache(target).exists()
    assert runtime.operations.read(identity)["state"] == "discarded"
    await runtime.close()


def test_installed_skill_display_names_preserve_directory_identity(tmp_path):
    from src.agent.plugins.package.trust import digest
    from src.agent.plugins.skills.inventory import inventory

    sources = {
        "skills/rhino-scene/SKILL.md": (
            "---\r\nname: rhino-scene\r\ndescription: Scene\r\nmetadata:\r\n"
            "  display-name: Rhino 场景速览\r\n---\r\nCall get_context.\r\n"
        ),
        "skills/plain/SKILL.md": "---\nname: plain\ndescription: Plain\n---\nText.",
    }
    hashes = {}
    for name, source in sources.items():
        path = tmp_path / name
        path.parent.mkdir(parents=True)
        content = source.encode()
        path.write_bytes(content)
        hashes[name] = digest(content)

    plain, scene = inventory(tmp_path, "rhino@market", hashes)
    assert plain.display_name == "plain"
    assert scene.display_name == "Rhino 场景速览"
    assert scene.title == "rhino-scene"
    assert scene.id.endswith("--rhino-scene")
