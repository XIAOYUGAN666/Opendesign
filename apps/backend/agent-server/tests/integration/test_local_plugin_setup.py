import os
import shutil
import subprocess
import sys
from pathlib import Path
from threading import Event

import pytest

from app.agent.plugin_runtime.install.setup import (
    SetupCancelled, SetupOperation, SetupRequest, _windows_child_path, parse_setup_result, run_setup_step,
)
from app.agent.plugin_runtime.configuration.service import PreferenceService
from app.agent.plugin_runtime.install import remove
from app.agent.plugin_runtime.install.commit import InstallCommitter
from app.agent.plugin_runtime.install.recovery import apply_setup
from app.agent.plugin_runtime.mcp.credentials import slot_target
from app.agent.plugin_runtime.package.manifest import MarketRelease
from app.agent.plugin_runtime.package.trust import digest
from app.agent.plugin_runtime.store.layout import PluginLayout
from app.agent.plugin_runtime.store.installed import InstalledStore


@pytest.mark.skipif(sys.platform != "win32", reason="Windows subprocess paths")
def test_setup_children_receive_shell_compatible_absolute_paths():
    assert _windows_child_path(Path(r"\\?\C:\test\setup.exe")) == r"C:\test\setup.exe"
    assert _windows_child_path(Path(r"\\?\UNC\host\share\setup.exe")) == r"\\host\share\setup.exe"
    assert _windows_child_path(Path(r"C:\test")) == r"C:\test"


def test_cancelled_operation_remains_visible_and_can_resume(tmp_path):
    from app.agent.plugin_runtime.service import PluginRuntime

    manager = PluginRuntime(tmp_path).operations
    identity = "a" * 32
    manager._write(
        {"id": identity, "action": "install", "stage": "prepare",
         "release": {"package_id": "example"}},
        state="failed", result={"type": "failed"},
    )
    assert manager._cancel_record(identity)["state"] == "cancelled"
    assert manager.latest("example")["id"] == identity
    assert manager._resume_record(identity, None, None)["state"] == "running"


def test_setup_cancel_stops_process_before_next_write(tmp_path):
    executable = Path(sys.executable)
    cancelled = Event()
    marker = tmp_path / "late-write"
    request = SetupRequest("operation", "execution", "1.0.0", "prepare")
    script = (
        "import json,sys,time;"
        "from pathlib import Path;"
        "request=json.loads(sys.stdin.readline());"
        "print(json.dumps(dict(request,type='progress')),flush=True);"
        "time.sleep(4);Path(sys.argv[1]).touch()"
    )
    with pytest.raises(SetupCancelled):
        run_setup_step(
            request, entry=executable.name,
            entry_digest=digest(executable.read_bytes()), cwd=executable.parent,
            args=("-c", script, str(marker)), timeout=10, cancel=cancelled,
            on_progress=lambda _: cancelled.set(),
        )
    assert not marker.exists()


@pytest.mark.asyncio
async def test_enable_retry_only_writes_preferences(tmp_path, monkeypatch):
    from dataclasses import asdict
    from app.agent.plugin_runtime.service import PluginRuntime

    runtime = PluginRuntime(tmp_path)
    release = MarketRelease(
        "official", "example", "1.0.0", 1, digest(b"archive"),
        "https://example.com/archive.zip",
    )
    runtime.installed.record(release, 0)
    record = {"id": "a" * 32, "action": "install", "stage": "enable", "release": asdict(release)}
    real_save = runtime.preferences.save_preference

    def fail_save(*args):
        raise OSError("injected preference failure")

    def forbidden(*args):
        pytest.fail("enable retry must not prepare package files or call setup")

    monkeypatch.setattr(runtime.operations, "_prepare_files", forbidden)
    monkeypatch.setattr(runtime.operations, "_invoke", forbidden)
    monkeypatch.setattr(runtime.preferences, "save_preference", fail_save)
    await runtime.operations._run(record, None, None)
    assert runtime.operations.read(record["id"])["state"] == "failed"
    monkeypatch.setattr(runtime.preferences, "save_preference", real_save)
    task = await runtime.operations.resume(record["id"], None, None)
    await runtime.operations.tasks[task["id"]]
    assert runtime.operations.read(record["id"])["state"] == "completed"
    assert runtime.preferences.read().values[("plugin", "official", "example")] is True


def test_package_operation_passes_only_declared_step_credential(tmp_path, monkeypatch):
    from types import SimpleNamespace
    import app.agent.plugin_runtime.install.operations as operations
    from app.agent.plugin_runtime.service import PluginRuntime

    runtime = PluginRuntime(tmp_path)
    release = MarketRelease(
        "official", "example", "1.0.0", 1, digest(b"archive"),
        "https://example.com/archive.zip",
    )
    package = runtime.installed.record(release, 0)
    setup = {"command": "probe.exe", "credentialSlots": {"prepare": "fixture-slot"}}
    metadata = SimpleNamespace(
        root=tmp_path, files={"probe.exe": digest(b"fixture")},
        manifest={"extensions": {"ai.opendesign.desktop": {"setup": setup}}},
    )
    monkeypatch.setattr(operations, "installed_metadata", lambda *_: metadata)
    monkeypatch.setattr(operations, "read_slot", lambda *_: None)
    calls = []
    monkeypatch.setattr(operations, "run_setup_step", lambda *_, **kwargs: calls.append(kwargs["secret"]))
    prepare = SetupRequest("operation", "execution", "1.0.0", "prepare")
    assert runtime.operations._invoke(package, prepare)["reason"] == "credentialMissing"
    assert calls == []
    monkeypatch.setattr(operations, "read_slot", lambda _, plugin, slot:
                        b"fixture" if (plugin, slot) == ("example", "fixture-slot") else None)
    runtime.operations._invoke(package, prepare)
    runtime.operations._invoke(package, SetupRequest("operation", "execution", "1.0.0", "uninstall-preview"))
    assert calls == [b"fixture", None]


def test_retry_reconciles_component_before_next_write(tmp_path):
    path = tmp_path / "operation.json"
    operation = SetupOperation.open(path, "install-1", "1.0.0")
    first = operation.begin("prepare")
    reopened = SetupOperation.open(path, "install-1", "1.0.0")
    recovered = reopened.begin("prepare")
    assert recovered.execution_id != first.execution_id
    assert recovered.reconcile
    with pytest.raises(ValueError, match="staleSetupExecution"):
        reopened.finish(first, {"type": "completed"})
    reopened.finish(recovered, {"type": "completed"})


def test_setup_result_requires_binding_and_one_terminal():
    request = SetupRequest("operation", "execution", "1.0.0", "prepare")
    valid = b'{"protocolVersion":1,"operationId":"operation","executionId":"execution","type":"completed"}\n'
    assert parse_setup_result(request, valid, 0)["type"] == "completed"
    for invalid in (b"", valid + valid, valid.replace(b'execution"', b'other"'), b" " * 65537):
        with pytest.raises(ValueError):
            parse_setup_result(request, invalid, 0)


def test_reconciliation_preserves_user_selection_after_process_restart(tmp_path):
    path = tmp_path / "operation.json"
    operation = SetupOperation.open(path, "install-1", "1.0.0")
    first = operation.begin("prepare")
    operation.finish(first, {"type": "selection", "selectionRequestId": "instances", "options": [{"id": "chosen"}]})
    selected = operation.begin("prepare", "instances", "chosen")

    reopened = SetupOperation.open(path, "install-1", "1.0.0")
    retry = reopened.begin("prepare")
    assert retry.reconcile
    assert retry.execution_id != selected.execution_id
    assert retry.selection_request_id == "instances"
    assert retry.option_id == "chosen"
    reopened.finish(retry, {"type": "failed", "reason": "dependencyUnavailable"})
    with pytest.raises(ValueError, match="invalidSetupSelection"):
        reopened.begin("prepare", "instances", "unexpected")
    assert reopened.begin("prepare").option_id == "chosen"


def test_slot_target_uses_existing_canonical_encoding():
    assert slot_target("source", "package", "key") == (
        "plugin-runtime/slot/a41c44e74f3e1b205f18e5cdf07b9d098f0b4e1237a94e65e8606d6d9ef9d015"
    )


@pytest.mark.skipif(sys.platform != "win32", reason="Windows handle list")
def test_setup_secret_uses_only_the_anonymous_handle():
    executable = Path(sys._base_executable).resolve()
    script = (
        "import json, msvcrt, os, sys;"
        "request=json.loads(sys.stdin.readline());"
        "fd=msvcrt.open_osfhandle(int(sys.argv[-1]), os.O_RDONLY);"
        "with_secret=os.fdopen(fd, 'rb').read();"
        "assert with_secret==bytes(range(11));"
        "assert repr(with_secret) not in repr(request) and repr(with_secret) not in repr(sys.argv);"
        "print(json.dumps(dict(request, type='completed')))"
    )
    request = SetupRequest("operation", "execution", "1.0.0", "prepare")
    result = run_setup_step(
        request, entry=executable.name, entry_digest=digest(executable.read_bytes()),
        cwd=executable.parent, args=("-c", script),
        secret=bytes(range(11)), timeout=10,
    )
    assert result["type"] == "completed"


def test_setup_reports_progress_before_process_exits(tmp_path):
    executable = Path(sys._base_executable).resolve()
    gate = tmp_path / "proceed"
    script = (
        "import json, sys, time; from pathlib import Path;"
        "request=json.loads(sys.stdin.readline());"
        "print(json.dumps(dict(request,type='progress')),flush=True);"
        "gate=Path(sys.argv[1]);"
        "exec('while not gate.exists(): time.sleep(.01)');"
        "print(json.dumps(dict(request,type='completed')),flush=True)"
    )
    request = SetupRequest("operation", "execution", "1.0.0", "prepare")
    result = run_setup_step(
        request, entry=executable.name, entry_digest=digest(executable.read_bytes()),
        cwd=executable.parent, args=("-c", script, str(gate)),
        timeout=5, on_progress=lambda _: gate.touch(),
    )
    assert result["type"] == "completed"


def test_uninstall_clears_old_slot_and_private_data(tmp_path, monkeypatch):
    layout = PluginLayout(tmp_path)
    preferences = PreferenceService(layout.root / "config.toml")
    preferences.save_preference(("plugin", "official", "example"), True, 0)
    preferences.save_preference(("tool", "example@official", "docs", "read"), False, 1)
    preferences.save_preference(("plugin", "official", "other"), True, 2)
    release = MarketRelease(
        "official", "example", "1.0.0", 1, digest(b"archive"),
        "https://example.com/archive.zip",
    )
    owned = layout.root / "data" / "official" / "example"
    owned.mkdir(parents=True)
    (owned / "setup.json").write_text("{}")
    removed = []
    monkeypatch.setattr(remove, "delete_slot", lambda *slot: removed.append(slot))
    remove.clear_plugin_state(
        layout, release, credential_fields=["old-slot", "current-slot"],
        credential_source="official", preferences=preferences,
        clear_authorization=lambda: removed.append("oauth"),
    )
    assert removed == [("official", "example", "old-slot"), ("official", "example", "current-slot"), "oauth"]
    assert not owned.exists()
    assert dict(preferences.read().values) == {("plugin", "official", "other"): True}


@pytest.mark.skipif(sys.platform != "win32", reason="Windows executable sharing")
def test_uninstall_retires_locked_files_and_reclaims_them_after_restart(tmp_path):
    layout = PluginLayout(tmp_path)
    store = InstalledStore(layout)
    preferences = PreferenceService(layout.root / "config.toml")
    release = MarketRelease(
        "official", "example", "1.0.0", 1, digest(b"archive"),
        "https://example.com/archive.zip",
    )
    store.record(release, 0)
    preferences.save_preference(("plugin", "official", "example"), True, 0)
    old_cache = layout.package_cache(release)
    old_data = layout.package_data(release)
    old_cache.mkdir(parents=True)
    old_data.mkdir(parents=True)
    executable = old_cache / "probe.exe"
    shutil.copyfile(Path(os.environ["SystemRoot"]) / "System32" / "cmd.exe", executable)
    child = subprocess.Popen(
        [str(executable), "/d", "/q"], cwd=old_cache, stdin=subprocess.PIPE,
        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
    )
    try:
        assert child.stdout is not None
        assert child.stdout.readline()
        remove.clear_plugin_state(
            layout, release, credential_fields=(), credential_source="official",
            preferences=preferences, clear_authorization=lambda: None,
        )
        assert child.poll() is None
        assert executable.is_file()
        assert store.read_current(release) is None
        assert not preferences.read().values
        reopened = PluginLayout(tmp_path)
        fresh_cache = reopened.package_cache(release)
        assert fresh_cache != old_cache
        assert reopened.package_data(release) != old_data
        fresh_cache.mkdir(parents=True)
        (fresh_cache / "fresh.txt").write_text("new installation")
        InstalledStore(reopened).record(release, 1)
        remove.reap_retired_files(reopened)
        assert executable.is_file()
    finally:
        child.terminate()
        child.communicate(timeout=5)
    remove.reap_retired_files(reopened)
    assert not old_cache.exists()
    assert not old_data.exists()
    assert (fresh_cache / "fresh.txt").read_text() == "new installation"


def test_replacement_keeps_old_version_unavailable_until_target_is_prepared(tmp_path):
    layout = PluginLayout(tmp_path)
    store = InstalledStore(layout)
    preferences = PreferenceService(layout.root / "config.toml")
    installer = InstallCommitter(store, preferences)
    old = MarketRelease("official", "example", "1.0.0", 1, digest(b"old"), "https://example.com/old")
    new = MarketRelease("official", "example", "2.0.0", 2, digest(b"new"), "https://example.com/new")
    store.record(old, 0)
    layout.package_cache(old).mkdir(parents=True)
    staging = layout.transactions / "verified"
    staging.mkdir(parents=True)
    target = installer.commit_files(new, staging, setup_required=True)
    assert store.read_current(new).release == old
    assert store.read_available(new) is None
    operation = SetupOperation.open(layout.transactions / "example.json", "setup", "2.0.0")
    assert apply_setup(installer, target, operation, "prepare", lambda _: {"type": "failed"})["type"] == "failed"
    assert store.read_available(new) is None

    def complete(request):
        assert request.reconcile
        return {"type": "completed"}

    apply_setup(installer, target, operation, "prepare", complete)
    assert store.read_available(new).release == new
    assert not layout.package_cache(old).exists()
