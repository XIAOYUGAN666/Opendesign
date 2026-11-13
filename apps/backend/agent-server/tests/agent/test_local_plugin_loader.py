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


def test_parent_switch_keeps_child_preference(tmp_path):
    service = PreferenceService(tmp_path / "config.toml")
    service.save_preference(("plugin", "official", "example"), True, 0)
    service.save_preference(("tool", "example@official", "docs", "write"), False, 1)
    service.save_preference(("plugin", "official", "example"), False, 2)
    assert not effective_enabled(service.read(), "official", "example", server="docs", tool="read")
    service.save_preference(("plugin", "official", "example"), True, 3)
    assert effective_enabled(service.read(), "official", "example", server="docs", tool="read")
    assert not effective_enabled(service.read(), "official", "example", server="docs", tool="write")
