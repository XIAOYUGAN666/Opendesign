from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from tests.support.agent_server_process import run_owned_test_command


def test_api_fixture_stops_only_recorded_tree_before_closing_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.support import workspace_runtime_stack as stack

    process = object()
    owned = (object(),)
    log = (tmp_path / "api.log").open("wb")
    calls = []

    def stop_tree(target, *, port, owned_processes):
        assert not log.closed
        calls.append((target, port, owned_processes))

    monkeypatch.setattr(stack, "_stop_process_tree", stop_tree)
    server = stack.TestApiServer(
        process=process, url="http://127.0.0.1:12345", log_stream=log,
        data_dir=tmp_path, agent_token="synthetic-agent-token",
        public_token="synthetic-public-token", tauri_token="synthetic-tauri-token",
        owned_processes=owned,
    )
    assert "synthetic-agent-token" not in repr(server)
    server.stop()
    server.stop()
    assert calls == [(process, 12345, owned)]
    assert log.closed


def test_api_fixture_reports_incomplete_cleanup_and_closes_log(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.support import workspace_runtime_stack as stack

    log = (tmp_path / "api.log").open("wb")
    def fail(*args, **kwargs):
        raise RuntimeError("capture incomplete")

    monkeypatch.setattr(stack, "_stop_process_tree", fail)
    server = stack.TestApiServer(
        process=object(), url="http://127.0.0.1:12345", log_stream=log,
        data_dir=tmp_path, agent_token="synthetic-agent-token",
        public_token="synthetic-public-token", tauri_token="synthetic-tauri-token",
    )
    with pytest.raises(RuntimeError, match="capture incomplete"):
        server.stop()
    assert log.closed
    assert not server._stopped


def test_direct_web_fixture_skips_before_importing_runtime(tmp_path: Path) -> None:
    root = Path(__file__).resolve().parents[2]
    target = root / "tests/integration/test_web_tools_roundtrip.py"
    code = (
        "import runpy, sys, pytest\n"
        "try: runpy.run_path(sys.argv[1])\n"
        "except pytest.skip.Exception as exc:\n"
        "    assert 'run_web_tools_hermetic' in str(exc)\n"
        "else: raise AssertionError('direct invocation was not skipped')\n"
        "assert 'tests.support.workspace_runtime_stack' not in sys.modules\n"
        "assert 'tests.fixtures.web_tool_probe' not in sys.modules\n"
    )
    names = ("PATH", "PATHEXT", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "USERPROFILE", "APPDATA", "LOCALAPPDATA")
    environment = {name: os.environ[name] for name in names if name in os.environ}
    result = subprocess.run(
        [sys.executable, "-c", code, str(target)], cwd=tmp_path, env=environment,
        capture_output=True, text=True, errors="replace", timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_hermetic_readiness_timeout_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import run_web_tools_hermetic as runner

    moments = iter((0.0, 0.0, 0.4, 0.8, 1.1))
    timeouts = []
    monkeypatch.setattr(runner, "_monotonic", lambda: next(moments))
    monkeypatch.setattr(runner, "_sleep", lambda _duration: None)
    def stalled(args, *, timeout, **kwargs):
        timeouts.append(timeout)
        raise subprocess.TimeoutExpired(args, timeout)

    monkeypatch.setattr(runner.subprocess, "run", stalled)
    with pytest.raises(TimeoutError):
        runner._wait_database_ready("owned-cid", env={}, budget=1.0, per_attempt=0.2)
    assert timeouts and all(0 < timeout <= 0.2 for timeout in timeouts)


def test_hermetic_readiness_failure_removes_only_owned_container(monkeypatch: pytest.MonkeyPatch) -> None:
    import json
    from tests.support import run_web_tools_hermetic as runner

    calls = []
    metadata = {"Image": "test-image", "Mounts": [],
        "HostConfig": {"Tmpfs": {"/var/lib/postgresql": ""}},
        "Config": {"Labels": {"codex.task": "web-tool-acceptance"}},
        "NetworkSettings": {"Ports": {"5432/tcp": [{"HostIp": "127.0.0.1", "HostPort": "23456"}]}}}
    def docker(args, **kwargs):
        calls.append(args)
        if args[:2] == ["image", "inspect"]: return "test-image"
        if args[0] == "run": return "owned-cid"
        if args[:2] == ["inspect", "owned-cid"]:
            return "web-tool-acceptance" if "Labels" in args[-1] else json.dumps(metadata)
        return ""

    monkeypatch.setattr(runner, "_run_docker", docker)
    monkeypatch.setattr(runner, "_container_ids", lambda env: {"other"})
    monkeypatch.setattr(runner, "_wait_database_ready", lambda *a, **k: (_ for _ in ()).throw(TimeoutError()))
    with pytest.raises(TimeoutError):
        with runner._owned_postgres({}):
            pytest.fail("not ready")
    assert [args for args in calls if args[0] == "rm"] == [["rm", "--force", "owned-cid"]]


def test_api_role_launch_uses_direct_interpreter_and_owned_cwd(tmp_path: Path) -> None:
    from tests.support.web_tools_hermetic_guard import _adapt_api_launch

    api_root = tmp_path / "api"
    guard = tmp_path / "guard"
    role_cwd = tmp_path / "role"
    args = ["uv", "run", "--project", str(api_root), "python", "-c", 'config = Config("alembic.ini")']
    kwargs = {"cwd": api_root, "env": {"PYTHONPATH": str(guard), "PHASE3_TEST_DATABASE_URL": "fixture"}}
    argv, adapted = _adapt_api_launch(args, kwargs, api_root=api_root, role_cwd=role_cwd)
    assert Path(argv[0]) == api_root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    assert argv[1] == "-c" and repr(str(api_root / "alembic.ini")) in argv[2]
    assert adapted["cwd"] == role_cwd
    assert adapted["env"]["PYTHONPATH"].split(os.pathsep) == [str(guard), str(api_root)]
    with pytest.raises(ValueError, match="unexpected test API command"):
        _adapt_api_launch(["other", *args[1:]], kwargs, api_root=api_root, role_cwd=role_cwd)


def test_hermetic_job_ambiguity_retains_owned_temp_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import run_web_tools_hermetic as runner

    monkeypatch.setattr(runner.tempfile, "gettempdir", lambda: str(tmp_path))
    captured = []
    def fail(phase, directory, env, **kwargs):
        captured.append((directory, Path(env["TEMP"]), Path(env["TMP"])))
        raise RuntimeError("job cleanup unconfirmed")
    monkeypatch.setattr(runner, "_pytest_in_job", fail)
    with pytest.raises(RuntimeError, match="unconfirmed"):
        runner._run_in_owned_root("startup", {}, port=1, secret="synthetic")
    root, temp, tmp = captured[0]
    assert temp == tmp and temp.is_relative_to(root) and root.is_dir()
    assert (root / ".web-tool-owner").is_file()


def test_hermetic_confirmed_job_contains_and_cleans_temp_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import run_web_tools_hermetic as runner

    monkeypatch.setattr(runner.tempfile, "gettempdir", lambda: str(tmp_path))
    captured = []
    def complete(phase, directory, env, **kwargs):
        captured.append((directory, Path(env["TEMP"]), Path(env["TMP"])))
        assert (directory / ".web-tool-owner").is_file()
        return 0
    monkeypatch.setattr(runner, "_pytest_in_job", complete)
    monkeypatch.setattr(runner, "_publish_owned_diagnostics", lambda *args, **kwargs: None)
    assert runner._run_in_owned_root("startup", {}, port=1, secret="synthetic") == 0
    root, temp, tmp = captured[0]
    assert temp == tmp and temp.is_relative_to(root)
    assert not root.exists()


def test_hermetic_diagnostics_keep_types_and_frames_without_secret_text(tmp_path: Path) -> None:
    import json
    from tests.support.web_tools_hermetic_guard import _exception_metadata, _log_metadata, _redact_owned_output

    secret = "synthetic-secret-NEVER-PRINT"
    url = "https://private.example/secret"
    dsn = "postgresql://user:password@127.0.0.1:1234/db"
    private = str(tmp_path / "private-location")
    try:
        try:
            raise ValueError(f"{secret} {url} {dsn} {private}")
        except ValueError as inner:
            raise RuntimeError(f"unknown failure {secret}") from inner
    except RuntimeError as error:
        metadata = _exception_metadata(error)
    assert [item["type"] for item in metadata] == ["RuntimeError", "ValueError"]
    assert all(item["category"] == "unknown" for item in metadata)
    assert any(frame["function"] == "test_hermetic_diagnostics_keep_types_and_frames_without_secret_text"
               for item in metadata for frame in item["frames"])
    fake_log = tmp_path / "owned.log"
    fake_log.write_text(f'  File "{private}", line 42, in secret_function\nRuntimeError: {secret} {url} {dsn}\n', encoding="utf-8")
    logs = _log_metadata(fake_log)
    assert logs and logs[0]["type"] == "RuntimeError"
    rendered = json.dumps({"exceptions": metadata, "logs": logs})
    assert all(value not in rendered for value in (secret, url, dsn, private))
    tail = _redact_owned_output(
        f"RuntimeError: dependency failed {secret} {url} {dsn} {private}",
        secrets={secret}, private_prefixes=(private,),
    )
    assert "RuntimeError: dependency failed" in tail
    assert all(value not in tail for value in (secret, url, dsn, private))
    long_tail = _redact_owned_output("x" * 70000 + secret + " safe end", secrets={secret}, private_prefixes=())
    assert len(long_tail) <= 65536 and secret not in long_tail and long_tail.endswith(" safe end")


def test_hermetic_diagnostic_publish_failure_retains_root(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import run_web_tools_hermetic as runner

    monkeypatch.setattr(runner.tempfile, "gettempdir", lambda: str(tmp_path))
    captured = []
    def fail_result(phase, directory, env, **kwargs):
        captured.append(directory)
        (directory / "pytest-output.txt").write_text("safe diagnostic", encoding="utf-8")
        return 1
    def fail_publish(*args, **kwargs):
        raise OSError("synthetic diagnostic failure")
    monkeypatch.setattr(runner, "_pytest_in_job", fail_result)
    monkeypatch.setattr(runner, "_publish_owned_diagnostics", fail_publish)
    with pytest.raises(OSError):
        runner._run_in_owned_root("startup", {}, port=1, secret="synthetic")
    assert captured[0].is_dir()
    assert (captured[0] / ".web-tool-owner").is_file()


def test_hermetic_published_diagnostics_redact_canaries(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import run_web_tools_hermetic as runner

    repo = tmp_path / "repo"
    fake_agent = repo / "apps" / "backend" / "agent-server"
    fake_agent.mkdir(parents=True)
    scratch = repo / ".superpowers" / "sdd" / "2026-11-07-deepseek-web-search"
    scratch.mkdir(parents=True)
    monkeypatch.setattr(runner, "ROOT", fake_agent)
    root = tmp_path / "owned"
    root.mkdir()
    secret = "synthetic-canary-secret"
    raw = f"RuntimeError: dependency failed {secret} postgresql://u:p@127.0.0.1:55/db {root}"
    (root / "pytest-output.txt").write_text(raw, encoding="utf-8")
    (root / "owned-api-startup.log").write_text(raw, encoding="utf-8")
    result = runner._publish_owned_diagnostics(root, secret).read_text(encoding="utf-8")
    assert "RuntimeError: dependency failed" in result
    assert secret not in result and "postgresql://" not in result and str(root) not in result


def test_hermetic_diagnostics_preserve_each_source_against_later_long_tail(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import run_web_tools_hermetic as runner

    repo = tmp_path / "repo"
    fake_agent = repo / "apps" / "backend" / "agent-server"
    fake_agent.mkdir(parents=True)
    scratch = repo / ".superpowers" / "sdd" / "2026-11-07-deepseek-web-search"
    scratch.mkdir(parents=True)
    monkeypatch.setattr(runner, "ROOT", fake_agent)
    owned = tmp_path / "owned"
    owned.mkdir()
    secret = "synthetic-source-token-CANARY"
    (owned / "pytest-output.txt").write_text(f"pytest early cause {secret}", encoding="utf-8")
    (owned / "owned-agent-startup.log").write_text(f"Agent early cause {secret}", encoding="utf-8")
    (owned / "owned-api-startup.log").write_text("x" * 70000 + f" API later tail {secret}", encoding="utf-8")
    result = runner._publish_owned_diagnostics(owned, secret).read_text(encoding="utf-8")
    assert "pytest early cause" in result and "Agent early cause" in result and "API later tail" in result
    assert secret not in result


def test_hermetic_diagnostics_reject_incomplete_capture(tmp_path: Path) -> None:
    from tests.support import run_web_tools_hermetic as runner

    (tmp_path / "pytest-output.txt").write_text("WEB_CAPTURE_FAILED", encoding="utf-8")
    with pytest.raises(RuntimeError, match="capture incomplete"):
        runner._publish_owned_diagnostics(tmp_path, "synthetic")


def test_hermetic_pytest_failure_retains_sanitized_traceback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from tests.support import run_web_tools_hermetic as runner
    from tests.support.web_tools_hermetic_guard import _EGRESS_GUARD, _minimal_environment

    secret = "synthetic-trace-token-CANARY"
    url = "https://private.example/trace"
    dsn = "postgresql://user:password@127.0.0.1:1234/db"
    target = tmp_path / "test_owned_canary.py"
    target.write_text(
        "from tests.support.web_tools_hermetic_guard import _remember_owned_secrets\n"
        f"def test_canary():\n    _remember_owned_secrets({{'API_SERVER_AGENT_TOKEN': {secret!r}}})\n"
        f"    raise RuntimeError({('dependency failed ' + secret + ' ' + url + ' ' + dsn + ' ' + str(tmp_path))!r})\n",
        encoding="utf-8",
    )
    (tmp_path / "sitecustomize.py").write_text(_EGRESS_GUARD, encoding="utf-8")
    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr(runner, "WEB_TEST", target)
    monkeypatch.setitem(runner.PHASE_FILTERS, "startup", "test_canary")
    environment = {**_minimal_environment(),
        "PYTHONPATH": os.pathsep.join((str(tmp_path), str(runner.ROOT))),
        "TEMP": str(tmp_path / "tmp"), "TMP": str(tmp_path / "tmp"),
        "WEB_TEST_ALLOWED_PORTS": "", "WEB_TEST_HERMETIC": "1"}
    assert runner._pytest_in_job("startup", tmp_path, environment) != 0
    text = (tmp_path / "pytest-output.txt").read_text(encoding="utf-8")
    assert "WEB_DIAGNOSTIC" in text and "RuntimeError: dependency failed" in text
    assert all(value not in text for value in (secret, url, dsn, str(tmp_path)))


@pytest.mark.skipif(os.name != "nt", reason="Windows process query encoding")
def test_windows_process_query_preserves_unicode_identity() -> None:
    from tests.support import agent_server_process as helper

    rows = helper._run_windows_process_query(
        "@{ProcessId=101;ParentProcessId=1;CreationTime=100;"
        "Name=([string][char]0x6D4B+[char]0x8BD5+'.exe');"
        "CommandLine=([string][char]0x6D4B+[char]0x8BD5+' owned.py')} | "
        "ConvertTo-Json -Compress"
    )

    assert len(rows) == 1
    assert rows[0].name == "测试.exe"
    assert rows[0].command_line == "测试 owned.py"
    assert rows[0].creation_time == 100


def _child_spawning_script(pid_path: Path, *, sleep_seconds: float) -> str:
    return (
        "import pathlib, subprocess, sys, time; "
        "child = subprocess.Popen([sys.executable, '-c', "
        "'import time; time.sleep(60)']); "
        f"pathlib.Path({str(pid_path)!r}).write_text(str(child.pid)); "
        f"time.sleep({sleep_seconds!r})"
    )


def _wait_until_pid_is_gone(pid: int) -> None:
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if os.name == "nt":
            result = subprocess.run(
                [
                    "powershell.exe",
                    "-NoProfile",
                    "-Command",
                    (
                        f"Get-CimInstance Win32_Process -Filter 'ProcessId = {pid}' | "
                        "Select-Object -ExpandProperty ProcessId"
                    ),
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            if not result.stdout.strip():
                return
        else:
            try:
                os.kill(pid, 0)
            except ProcessLookupError:
                return
        time.sleep(0.05)
    raise AssertionError(f"Owned child process {pid} remained alive.")


def test_owned_command_returns_a_successful_exit_code(tmp_path: Path) -> None:
    pid_path = tmp_path / "child.pid"

    exit_code = run_owned_test_command(
        [sys.executable, "-c", _child_spawning_script(pid_path, sleep_seconds=2)],
        cwd=tmp_path,
        env={},
        timeout=5,
    )

    assert exit_code == 0
    _wait_until_pid_is_gone(int(pid_path.read_text(encoding="utf-8")))


def _windows_row(pid: int, parent: int, created: int):
    import json

    from tests.support import agent_server_process as helper

    return helper._decode_windows_process_rows(
        json.dumps(
            {
                "ProcessId": pid,
                "ParentProcessId": parent,
                "Name": "python.exe",
                "CommandLine": "python owned.py",
                "CreationTime": created,
            }
        )
    )[0]


@pytest.mark.skipif(os.name != "nt", reason="Windows console signal contract")
@pytest.mark.parametrize(
    "identity",
    ["exact", "wrong_pid", "wrong_creation", "exited", "no_handle", "no_root"],
)
def test_windows_graceful_stop_signals_only_original_live_root_handle(
    monkeypatch: pytest.MonkeyPatch,
    identity: str,
) -> None:
    from tests.support import agent_server_process as helper

    signals = []

    class Process:
        pid = 101
        _handle = 999

        def poll(self):
            return 0 if identity == "exited" else None

        def send_signal(self, event):
            signals.append((self._handle, event))

        def wait(self, **_):
            return 0

    class Kernel:
        def GetProcessId(self, handle):
            return 202 if identity == "wrong_pid" else 101

        def GetProcessTimes(self, handle, created, *_):
            created._obj.dwLowDateTime = 200 if identity == "wrong_creation" else 100
            created._obj.dwHighDateTime = 0
            return 1

        def TerminateProcess(self, handle, code):
            return 1

    process = Process()
    if identity == "no_handle":
        process._handle = None
    roots = () if identity == "no_root" else (_windows_row(101, 1, 100),)
    monkeypatch.setattr(helper, "_windows_kernel", lambda: Kernel())
    monkeypatch.setattr(helper, "_extend_windows_process_tree", lambda rows: rows)
    monkeypatch.setattr(helper, "_force_owned_windows_processes", lambda rows: None)
    monkeypatch.setattr(
        helper, "_wait_for_windows_process_tree", lambda rows, **_: (rows, [])
    )

    if identity == "no_root":
        with pytest.raises(RuntimeError, match="descendant.*unknown"):
            helper._stop_process_tree(process, port=None, owned_processes=roots)
    else:
        helper._stop_process_tree(process, port=None, owned_processes=roots)

    assert signals == (
        [(999, helper.signal.CTRL_BREAK_EVENT)] if identity == "exact" else []
    )
    assert process._handle == (None if identity == "no_handle" else 999)


@pytest.mark.skipif(os.name != "nt", reason="Windows handle cleanup contract")
@pytest.mark.parametrize("capture_query", [1, 2])
def test_windows_capture_failure_stops_original_root_and_reports_unknown_tree(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capture_query: int,
) -> None:
    from tests.support import agent_server_process as helper

    terminated = []
    queries = 0

    class Process:
        pid = 101
        _handle = 999

        def poll(self):
            return 1 if terminated else None

        def wait(self, **_):
            if not terminated:
                raise subprocess.TimeoutExpired("fake-owned-root", 0.1)
            return 1

        def send_signal(self, event):
            pytest.fail("A root without captured ownership must not receive a signal")

    class Kernel:
        def GetProcessId(self, handle):
            return 101

        def GetProcessTimes(self, handle, created, *_):
            created._obj.dwLowDateTime = 100
            created._obj.dwHighDateTime = 0
            return 1

        def TerminateProcess(self, handle, code):
            terminated.append(handle)
            return 1

    def rows():
        nonlocal queries
        queries += 1
        if queries == capture_query:
            raise TimeoutError("CIM capture query failed")
        return [_windows_row(101, 1, 100)]

    executable = tmp_path / ".venv" / "Scripts" / "langgraph.exe"
    executable.parent.mkdir(parents=True)
    executable.touch()
    monkeypatch.setattr(helper, "_windows_kernel", lambda: Kernel())
    monkeypatch.setattr(helper, "_all_windows_process_rows", rows)
    monkeypatch.setattr(helper, "_port_accepts_connections", lambda _: False)
    # This case tests root ownership after a fake Popen failure, not netsh.
    monkeypatch.setattr(helper, "_reserve_loopback_port", lambda: 32123)
    monkeypatch.setattr(helper.subprocess, "Popen", lambda *_, **__: Process())

    with (
        pytest.raises(RuntimeError, match="descendant.*unknown") as failure,
        helper.running_agent_server(tmp_path, workspace_root=tmp_path),
    ):
        pytest.fail("Capture failure must prevent readiness")

    assert isinstance(failure.value.__context__, TimeoutError)
    assert "CIM capture query failed" in str(failure.value.__context__)
    assert terminated == [999]


def test_server_failed_stop_remains_retryable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from tests.support import agent_server_process as helper

    calls = []

    def stop(*_, **__):
        calls.append(True)
        if len(calls) == 1:
            raise TimeoutError("cleanup failed")

    monkeypatch.setattr(helper, "_stop_process_tree", stop)
    server = helper.TestAgentServer(
        process=None,
        port=101,
        url="http://127.0.0.1:101",
        output_path=tmp_path / "output",
        internal_token="fixture",
        ui_token="fixture",
        control_token="fixture",
        output_stream=(tmp_path / "output").open("wb"),
    )
    with pytest.raises(TimeoutError, match="cleanup failed"):
        server.stop()
    assert not server._stopped

    server.stop()
    assert server._stopped
    assert len(calls) == 2


@pytest.mark.skipif(os.name != "nt", reason="Windows handle cleanup contract")
def test_windows_live_root_wait_timeout_is_not_suppressed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from types import SimpleNamespace

    from tests.support import agent_server_process as helper

    terminated = []

    def wait(**_):
        if not terminated:
            raise subprocess.TimeoutExpired("fake-owned-root", 0.1)
        return 1

    process = SimpleNamespace(pid=101, _handle=999, poll=lambda: None, wait=wait)
    kernel = SimpleNamespace(
        GetProcessId=lambda _: 101,
        TerminateProcess=lambda handle, _: terminated.append(handle) or 1,
    )
    monkeypatch.setattr(helper, "_windows_kernel", lambda: kernel)
    monkeypatch.setattr(helper, "_windows_creation_time", lambda *_: 100)
    monkeypatch.setattr(helper, "_extend_windows_process_tree", lambda rows: rows)
    monkeypatch.setattr(helper, "_signal_owned_windows_root", lambda *_: None)
    monkeypatch.setattr(
        helper, "_wait_for_windows_process_tree", lambda rows, **_: (rows, [])
    )

    with pytest.raises(subprocess.TimeoutExpired):
        helper._stop_process_tree(
            process, port=None, owned_processes=(_windows_row(101, 1, 100),)
        )

    assert terminated == [999]


@pytest.mark.skipif(os.name != "nt", reason="Windows handle cleanup contract")
def test_windows_empty_capture_terminates_actual_owned_python_root(
    tmp_path: Path,
) -> None:
    from tests.support import agent_server_process as helper

    process = subprocess.Popen(
        [sys._base_executable, "-c", "import time; time.sleep(60)"],
        cwd=tmp_path,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
    )
    try:
        with pytest.raises(RuntimeError, match="descendant.*unknown"):
            helper._stop_process_tree(process, port=None, owned_processes=())
        assert process.poll() is not None
    finally:
        # Own actual Popen handle only: keep this regression safe if it fails.
        if process.poll() is None:
            process.kill()
        process.wait(timeout=5)


@pytest.mark.parametrize("parent_exists", [False, True])
def test_windows_tree_does_not_expand_missing_or_reused_parent(
    monkeypatch: pytest.MonkeyPatch,
    parent_exists: bool,
) -> None:
    from tests.support import agent_server_process as helper

    owned = _windows_row(101, 1, 100)
    current = [_windows_row(102, 101, 300)]
    if parent_exists:
        current.append(_windows_row(101, 1, 200))
    monkeypatch.setattr(helper, "_all_windows_process_rows", lambda: current)

    assert helper._extend_windows_process_tree((owned,)) == (owned,)


def test_windows_matching_rejects_same_command_with_different_creation_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support import agent_server_process as helper

    owned = _windows_row(101, 1, 100)
    monkeypatch.setattr(
        helper, "_windows_process_rows", lambda _: [_windows_row(101, 1, 200)]
    )

    assert helper._matching_windows_processes((owned,)) == []


def test_windows_tree_rejects_child_predating_current_parent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from tests.support import agent_server_process as helper

    owned = _windows_row(101, 1, 200)
    monkeypatch.setattr(
        helper,
        "_all_windows_process_rows",
        lambda: [owned, _windows_row(102, 101, 100)],
    )

    assert helper._extend_windows_process_tree((owned,)) == (owned,)


@pytest.mark.parametrize("root_exists", [False, True])
def test_windows_capture_rejects_missing_or_reused_owned_root(
    monkeypatch: pytest.MonkeyPatch,
    root_exists: bool,
) -> None:
    from tests.support import agent_server_process as helper

    class OwnedRoot:
        pid = 101
        _handle = 999

    class Kernel:
        def GetProcessTimes(self, handle, created, *_):
            created._obj.dwLowDateTime = 100
            created._obj.dwHighDateTime = 0
            return 1

    rows = [_windows_row(102, 101, 300)]
    if root_exists:
        rows.append(_windows_row(101, 1, 200))
    monkeypatch.setattr(helper, "_windows_kernel", lambda: Kernel(), raising=False)
    monkeypatch.setattr(helper, "_all_windows_process_rows", lambda: rows)

    assert (
        helper._capture_windows_process_tree(OwnedRoot(), allow_exited_root=True) == ()
    )


@pytest.mark.parametrize("handle_creation", [100, 200])
def test_windows_force_cleanup_terminates_only_the_verified_open_handle(
    monkeypatch: pytest.MonkeyPatch,
    handle_creation: int,
) -> None:
    from tests.support import agent_server_process as helper

    owned = _windows_row(101, 1, 100)
    terminated = []
    closed = []
    commands = []

    class Kernel:
        def OpenProcess(self, *_):
            return 999

        def GetProcessTimes(self, handle, created, *_):
            created._obj.dwLowDateTime = handle_creation
            created._obj.dwHighDateTime = 0
            return 1

        def TerminateProcess(self, handle, code):
            terminated.append(handle)
            return 1

        def CloseHandle(self, handle):
            closed.append(handle)
            return 1

    monkeypatch.setattr(helper, "_windows_kernel", lambda: Kernel(), raising=False)
    monkeypatch.setattr(helper, "_matching_windows_processes", lambda rows: list(rows))
    monkeypatch.setattr(
        helper.subprocess, "run", lambda args, **_: commands.append(args)
    )

    helper._force_owned_windows_processes([owned])

    assert terminated == ([999] if handle_creation == 100 else [])
    assert commands == []
    assert closed == [999]


def test_owned_command_timeout_cleans_descendants(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid_path = tmp_path / "child.pid"
    if os.name == "nt":
        from tests.support import windows_job

        real_wait = windows_job.wait_process

        def wait_after_child_started(process: int, timeout: float) -> None:
            # Assert descendant cleanup, independently of interpreter startup speed.
            # The real command timeout and Job Object termination remain unchanged.
            deadline = time.monotonic() + 5
            while not pid_path.exists():
                if time.monotonic() >= deadline:
                    raise AssertionError("Test child did not start")
                time.sleep(0.01)
            assert timeout == 0.2
            real_wait(process, timeout)

        monkeypatch.setattr(windows_job, "wait_process", wait_after_child_started)

    with pytest.raises(TimeoutError, match="timed out"):
        run_owned_test_command(
            [
                sys.executable,
                "-c",
                ("import time; time.sleep(0.4); " if os.name == "nt" else "")
                + _child_spawning_script(pid_path, sleep_seconds=60),
            ],
            cwd=tmp_path,
            env={},
            timeout=0.2,
        )

    _wait_until_pid_is_gone(int(pid_path.read_text(encoding="utf-8")))


def test_owned_command_can_use_a_sanitized_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    sentinel = "PHASE0_TEST_PARENT_ONLY"
    monkeypatch.setenv(sentinel, "not-for-child")
    environment = {
        name: value for name, value in os.environ.items() if name != sentinel
    }

    exit_code = run_owned_test_command(
        [
            sys.executable,
            "-c",
            "import os, sys; sys.exit(0 if os.getenv('PHASE0_TEST_PARENT_ONLY') is None else 1)",
        ],
        cwd=tmp_path,
        env=environment,
        timeout=5,
        inherit_environment=False,
    )

    assert exit_code == 0


def test_owned_command_interrupt_cleans_descendants(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pid_path = tmp_path / "child.pid"
    real_wait = subprocess.Popen.wait
    interrupted = False

    def interrupt_once(
        self: subprocess.Popen[bytes], timeout: float | None = None
    ) -> int:
        nonlocal interrupted
        if not interrupted and timeout is not None:
            interrupted = True
            raise KeyboardInterrupt
        return real_wait(self, timeout=timeout)

    monkeypatch.setattr(subprocess.Popen, "wait", interrupt_once)
    if os.name == "nt":
        from tests.support import windows_job

        def interrupt_job(_process: int, _timeout: float) -> None:
            deadline = time.monotonic() + 5
            while not pid_path.exists():
                if time.monotonic() >= deadline:
                    raise AssertionError("Test child did not start")
                time.sleep(0.01)
            raise KeyboardInterrupt

        monkeypatch.setattr(windows_job, "wait_process", interrupt_job)

    with pytest.raises(KeyboardInterrupt):
        run_owned_test_command(
            [
                sys.executable,
                "-c",
                _child_spawning_script(pid_path, sleep_seconds=60),
            ],
            cwd=tmp_path,
            env={},
            timeout=5,
        )

    _wait_until_pid_is_gone(int(pid_path.read_text(encoding="utf-8")))

@pytest.mark.skipif(os.name != "nt", reason="Windows CIM ownership")
def test_cim_snapshot_ignores_rows_without_creation_identity(monkeypatch):
    from tests.support import agent_server_process as helper
    original = subprocess.run
    def query(args, **kwargs):
        fixture = "function Get-CimInstance { param($ClassName,$Filter) @([pscustomobject]@{ProcessId=1;ParentProcessId=0;Name='unknown';CommandLine='';CreationDate=$null}, [pscustomobject]@{ProcessId=2;ParentProcessId=0;Name='owned-test';CommandLine='owned-test';CreationDate=[datetime]'2026-01-01'}) }; "
        return original([*args[:-1], fixture + args[-1]], **kwargs)
    monkeypatch.setattr(helper.subprocess, "run", query)
    assert [row.pid for row in helper._all_windows_process_rows()] == [2]
