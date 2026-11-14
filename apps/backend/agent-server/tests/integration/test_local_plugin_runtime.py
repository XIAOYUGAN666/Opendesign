from dataclasses import replace
from zipfile import ZipFile, ZipInfo

import pytest
import httpx
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.agent.plugin_runtime.configuration.service import PreferenceService
from app.agent.plugin_runtime.configuration.package_settings import PackageSettings
from app.agent.plugin_runtime.install.commit import InstallCommitter
from app.agent.plugin_runtime.install.stage import stage_archive
from app.agent.plugin_runtime.marketplace import MarketIndex
from app.agent.plugin_runtime.package.manifest import MarketRelease
from app.agent.plugin_runtime.package.trust import PublisherTrust, canonical_bytes, digest, verify_signature
from app.agent.plugin_runtime.store.installed import InstalledStore
from app.agent.plugin_runtime.store.layout import PluginLayout
from app.agent.plugin_runtime.service import PluginRuntime
from app.control_api.plugin_management import routes
from starlette.applications import Starlette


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

    mcp_status = import_module("app.control_api.plugin_management.mcp_status")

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
    from app.agent.plugin_runtime import marketplace

    runtime = PluginRuntime(tmp_path)
    commit = "a" * 40
    release = MarketRelease("official", "example", "1.0.0", 1, digest(b"fixture"),
                            f"https://github.com/{marketplace._REPOSITORY}/releases/download/v1/example.zip")

    async def market_bytes(_, url):
        return canonical_bytes({"sha": commit}) if url.endswith("/main") else b"fixture"

    def accept_catalog(*_):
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
    guard = BlockBuster("app")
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
    module = import_module("app.control_api.plugin_management.configuration")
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
