import pytest

from app.agent.plugin_runtime.configuration.service import PreferenceService
from app.agent.plugin_runtime.loader import effective_approval, effective_enabled


def test_save_preference_bypasses_install_and_mcp(tmp_path, monkeypatch):
    service = PreferenceService(tmp_path / "config.toml")
    assert service.save_preference(("plugin", "example"), False, 0).version == 1
    monkeypatch.setattr(service.store, "write", lambda *_: pytest.fail("stale write"))
    with pytest.raises(ValueError, match="configurationConflict"):
        service.save_preference(("plugin", "example"), True, 0)
    assert service.read().values[("plugin", "example")] is False


def test_approval_inheritance_and_restart(tmp_path):
    path = tmp_path / "config.toml"
    service = PreferenceService(path)
    service.save_preference(("server", "example", "docs", "approval"), "prompt", 0)
    service.save_preference(("tool", "example", "docs", "read", "approval"), "writes", 1)
    snapshot = PreferenceService(path).read()
    assert effective_approval(snapshot, "example", "docs", "read") == "writes"
    assert effective_approval(snapshot, "example", "docs", "search") == "prompt"
    assert effective_approval(snapshot, "example", "other", "search") == "auto"


def test_connector_approval_resets_only_its_tool_approvals_in_one_write(tmp_path, monkeypatch):
    path = tmp_path / "config.toml"
    service = PreferenceService(path)
    plugin = "example@official"
    connector = ("server", plugin, "docs", "approval")
    service.save_preference(connector, "prompt", 0)
    service.save_preference(("tool", plugin, "docs", "undiscovered", "approval"), "writes", 1)
    service.save_preference(("tool", plugin, "docs", "read"), False, 2)
    service.save_preference(("tool", plugin, "other", "read", "approval"), "writes", 3)
    writes = []
    original_write = service.store.write

    def write(snapshot):
        writes.append(snapshot.version)
        original_write(snapshot)

    monkeypatch.setattr(service.store, "write", write)
    receipt = service.save_preference(connector, "prompt", 4)
    assert receipt.version == 5
    assert writes == [5]
    snapshot = PreferenceService(path).read()
    assert effective_approval(snapshot, plugin, "docs", "undiscovered") == "prompt"
    assert effective_approval(snapshot, plugin, "docs", "new-tool") == "prompt"
    assert effective_approval(snapshot, plugin, "other", "read") == "writes"
    assert snapshot.values[("tool", plugin, "docs", "read")] is False


def test_parent_switch_keeps_child_preference(tmp_path):
    service = PreferenceService(tmp_path / "config.toml")
    service.save_preference(("plugin", "official", "example"), True, 0)
    service.save_preference(("tool", "example@official", "docs", "write"), False, 1)
    service.save_preference(("plugin", "official", "example"), False, 2)
    assert not effective_enabled(service.read(), "official", "example", server="docs", tool="read")
    service.save_preference(("plugin", "official", "example"), True, 3)
    assert effective_enabled(service.read(), "official", "example", server="docs", tool="read")
    assert not effective_enabled(service.read(), "official", "example", server="docs", tool="write")
