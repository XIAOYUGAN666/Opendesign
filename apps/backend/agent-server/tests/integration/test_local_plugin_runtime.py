from dataclasses import replace
from zipfile import ZipFile, ZipInfo

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from app.agent.plugin_runtime.configuration.package_settings import PackageSettings
from app.agent.plugin_runtime.configuration.service import PreferenceService
from app.agent.plugin_runtime.install.commit import InstallCommitter
from app.agent.plugin_runtime.install.stage import stage_archive
from app.agent.plugin_runtime.marketplace import MarketIndex
from app.agent.plugin_runtime.package.manifest import MarketRelease
from app.agent.plugin_runtime.package.trust import PublisherTrust, canonical_bytes, digest, verify_signature
from app.agent.plugin_runtime.store.installed import InstalledStore
from app.agent.plugin_runtime.store.layout import PluginLayout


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
