"""Official HTTP/SDK round trips against an isolated Workspace test stack."""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4
from zipfile import ZipFile
from unittest.mock import patch
from urllib.parse import urlsplit

import pytest
import httpx

if os.environ.get("WEB_TEST_HERMETIC") != "1" or socket.socket.connect.__module__ != "sitecustomize":
    pytest.skip("Use python -m tests.support.run_web_tools_hermetic --phase acceptance", allow_module_level=True)

from langgraph_sdk import get_sync_client
from tests.support.web_tools_hermetic_guard import (
    _EGRESS_GUARD, _minimal_environment, _guarded_child_environment, _adapt_api_launch,
    _OWNED_SECRETS, _OWNED_LOG_FILES, _remember_owned_secrets, _redact_owned_output,
)

from tests.fixtures.web_tool_probe import FIXTURE_KEY
from tests.support import agent_server_process as process_support
from tests.support import workspace_runtime_stack as stack_support
from tests.support.workspace_runtime_stack import running_workspace_runtime_stack







def test_guard_loaded_before_pytest_collection():
    assert os.environ.get("WEB_TEST_GUARD_LOADED") == "1"
    assert "sitecustomize" in sys.modules
    assert socket.socket.connect.__module__ == "sitecustomize"


def test_langgraph_validation_isolation_uses_utf8(tmp_path):
    """The installed Server resource must decode in a cold hermetic child."""
    (tmp_path / "sitecustomize.py").write_text(_EGRESS_GUARD, encoding="utf-8")
    code = r'''
import os
import socket
import sys
assert os.environ.get('WEB_TEST_GUARD_LOADED') == '1'
assert socket.socket.connect.__module__ == 'sitecustomize'
from langgraph_api import validation
assert validation.openapi['openapi'].startswith('3.')
assert sys.flags.utf8_mode == 1
assert sys.stdout.encoding == sys.stderr.encoding == 'utf-8'
assert os.environ['PYTHONUTF8'] == '1'
assert os.environ['PYTHONIOENCODING'] == 'utf-8'
'''
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=tmp_path,
        env={**_minimal_environment(), "PYTHONPATH": str(tmp_path),
             "WEB_TEST_ALLOWED_PORTS": ""},
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30,
    )
    assert result.returncode == 0, result.stderr




def test_child_roles_receive_only_owned_numeric_ports():
    database = "postgresql://synthetic:synthetic@127.0.0.1:25432/fixture"
    common = {"API_SERVER_TEST_ADMIN_URL": database, "DATABASE_URL": database}
    agent = _guarded_child_environment({**common, "PHASE0_INTERNAL_TOKEN": "fixture",
        "AGENT_SERVER_URL": "http://127.0.0.1:12341", "API_SERVER_URL": "http://127.0.0.1:12342"})
    assert agent["WEB_TEST_ALLOWED_PORTS"] == "12341,12342"
    assert "DATABASE_URL" not in agent and "API_SERVER_TEST_ADMIN_URL" not in agent
    api = _guarded_child_environment({**common, "PHASE3_API_PORT": "12342"})
    assert api["WEB_TEST_ALLOWED_PORTS"] == "12342,25432"
    assert "API_SERVER_TEST_ADMIN_URL" not in api
def test_preimport_egress_guard_blocks_unowned_ports(tmp_path):
    (tmp_path / "sitecustomize.py").write_text(_EGRESS_GUARD, encoding="utf-8")
    code = r'''
import socket
import os
assert os.environ.get('WEB_TEST_GUARD_LOADED') == '1'
import sys
assert 'sitecustomize' in sys.modules and socket.socket.connect.__module__ == 'sitecustomize'
left, right = socket.socketpair()
left.close()
right.close()
try:
    socket.getaddrinfo('external.example', 443)
except PermissionError:
    pass
else:
    raise AssertionError('external DNS was not blocked')
for address in [('127.0.0.1', 2), ('192.0.2.1', 1)]:
    with socket.socket() as sock:
        try:
            sock.connect(address)
        except PermissionError:
            pass
        else:
            raise AssertionError('unowned address was not blocked')
with socket.socket() as sock:
    try:
        sock.connect(('127.0.0.1', 1))
    except PermissionError:
        raise AssertionError('owned port blocked')
    except OSError:
        pass
'''
    result = subprocess.run(
        [sys.executable, "-c", code],
        env={**_minimal_environment(), "PYTHONPATH": str(tmp_path),
             "WEB_TEST_ALLOWED_PORTS": "1"},
        capture_output=True, text=True, timeout=15,
    )
    assert result.returncode == 0, result.stderr


def test_async_httpx_guard_blocks_before_underlying_transport(tmp_path):
    (tmp_path / "sitecustomize.py").write_text(_EGRESS_GUARD, encoding="utf-8")
    code = r'''
import asyncio
import httpx
import sitecustomize
reached = []
async def sentinel(loop, protocol_factory, host=None, port=None, *args, **kwargs):
    reached.append((host, port))
    raise OSError('synthetic transport sentinel')
sitecustomize.original_async_connect = sentinel
async def main():
    async with httpx.AsyncClient(trust_env=False) as client:
        for url in ('http://127.0.0.1:2/', 'http://192.0.2.1:1/'):
            try:
                await client.get(url)
            except httpx.HTTPError:
                pass
            else:
                raise AssertionError('unowned HTTP request succeeded')
        assert reached == [], reached
        try:
            await client.get('http://127.0.0.1:1/')
        except httpx.HTTPError:
            pass
        else:
            raise AssertionError('sentinel unexpectedly returned')
        assert reached == [('127.0.0.1', 1)], reached
asyncio.run(main())
'''
    result = subprocess.run(
        [sys.executable, "-c", code],
        cwd=tmp_path,
        env={**_minimal_environment(), "PYTHONPATH": str(tmp_path),
             "WEB_TEST_ALLOWED_PORTS": "1"},
        capture_output=True, text=True, errors="replace", timeout=30,
    )
    assert result.returncode == 0, result.stderr


def test_agent_import_blocks_daily_dotenv_before_bootstrap(tmp_path):
    guard = tmp_path / "guard"
    guard.mkdir()
    (guard / "sitecustomize.py").write_text(_EGRESS_GUARD, encoding="utf-8")
    agent_root = Path(__file__).resolve().parents[3]
    api_root = agent_root
    code = r'''
import pathlib
import sys
import os
assert os.environ.get('WEB_TEST_GUARD_LOADED') == '1'
import socket
assert 'sitecustomize' in sys.modules and socket.socket.connect.__module__ == 'sitecustomize'
for path in sys.argv[1:]:
    try:
        pathlib.Path(path).open()
    except PermissionError:
        pass
    else:
        raise AssertionError('dotenv guard did not reject an attempt')
import src.agent.graphs.main
import langgraph_cli.cli
'''
    environment = {
        **_minimal_environment(), "PYTHONPATH": os.pathsep.join((str(guard), str(agent_root))),
        "WEB_TEST_ALLOWED_PORTS": "", "LANGSMITH_TRACING": "false",
        "LANGCHAIN_TRACING_V2": "false", "HF_HUB_OFFLINE": "1",
        "DO_NOT_TRACK": "1", "ANONYMIZED_TELEMETRY": "false",
    }
    result = subprocess.run(
        [sys.executable, "-c", code, str(agent_root / ".env"),
         str(api_root / ".env"), str(api_root / ".env.bailian.local")],
        cwd=tmp_path, env=environment, capture_output=True, text=True, errors="replace", timeout=60,
    )
    assert result.returncode == 0, result.stderr


@contextmanager
def _start_agent_without_admin(application_dir, **kwargs):
    shutil.copy2(Path(__file__).parents[2] / "fixtures" / "web_tool_probe.py", application_dir)
    config_path = application_dir / kwargs.get("config_name", "langgraph.json")
    config = json.loads(config_path.read_text(encoding="utf-8"))
    config["env"] = {"WEB_TEST_ISOLATED": "1"}
    origin = os.environ.get("WEB_TEST_BROWSER_ORIGIN")
    if origin:
        config["http"]["cors"] = {
            "allow_origins": [origin], "allow_methods": ["*"], "allow_headers": ["*"],
            "expose_headers": ["*"],
        }
    config_path.write_text(json.dumps(config), encoding="utf-8")
    kwargs["extra_env"] = {**kwargs.get("extra_env", {}),
                           "AGENT_SERVER_STATE_DIR": str(application_dir / "state")}
    admin_url = os.environ.pop("API_SERVER_TEST_ADMIN_URL", None)
    try:
        with process_support.running_agent_server(application_dir, **kwargs) as server:
            yield server
    finally:
        if admin_url is not None:
            os.environ["API_SERVER_TEST_ADMIN_URL"] = admin_url


def test_agent_child_environment_excludes_database_admin(tmp_path, monkeypatch):
    captured = {}

    class FakeProcess:
        pid = 1

    def fake_start(*args, **kwargs):
        captured.update(kwargs["env"])
        return FakeProcess()

    monkeypatch.setenv("API_SERVER_TEST_ADMIN_URL", "synthetic-admin-marker")
    monkeypatch.setattr(process_support.subprocess, "Popen", fake_start)
    monkeypatch.setattr(process_support, "_reserve_loopback_port", lambda: 23456)
    monkeypatch.setattr(process_support, "_wait_until_ready", lambda server: None)
    monkeypatch.setattr(process_support, "_capture_windows_process_tree", lambda process: ())
    monkeypatch.setattr(process_support.TestAgentServer, "stop", lambda server: server.output_stream.close())
    (tmp_path / "langgraph.json").write_text('{"env":".env"}', encoding="utf-8")
    with _start_agent_without_admin(tmp_path, workspace_root=Path(__file__).resolve().parents[3]):
        assert "API_SERVER_TEST_ADMIN_URL" not in captured
        assert captured["PYTHONUTF8"] == "1"
        assert captured["PYTHONIOENCODING"] == "utf-8"
        assert json.loads((tmp_path / "langgraph.json").read_text(encoding="utf-8"))["env"] == {"WEB_TEST_ISOLATED": "1"}
    assert os.environ["API_SERVER_TEST_ADMIN_URL"] == "synthetic-admin-marker"


@pytest.mark.parametrize("path_kind", ["file", "module"])
@pytest.mark.parametrize("corruption", ["valid", "absent", "cross-thread", "cross-run"])
def test_agent_child_environment_cancel_auth_loader_identity(monkeypatch, path_kind, corruption):
    """Exercise the installed Auth loader and dispatch against the request marker."""
    from types import SimpleNamespace
    from uuid import UUID

    # Match the installed run_server defaults without starting any service.
    monkeypatch.setenv("REDIS_URI", "fake")
    monkeypatch.setenv("DATABASE_URI", ":memory:")
    monkeypatch.setenv("LANGGRAPH_RUNTIME_EDITION", "inmem")
    monkeypatch.setenv("LANGSMITH_LANGGRAPH_API_VARIANT", "local_dev")
    from langgraph_api.auth import custom as official_auth
    from langgraph_sdk.client import SyncLangGraphClient
    from starlette.applications import Starlette
    from starlette.responses import JSONResponse
    from starlette.routing import Route
    from starlette.testclient import TestClient

    import src.interfaces.langgraph.auth as canonical_auth
    from src.interfaces.langgraph.run_requests import RunRequestMiddleware
    from src.agent.workspace.thread_binding import ThreadBinding

    root = Path(__file__).resolve().parents[3]
    auth_path = str(root / "src/interfaces/langgraph/auth.py") + ":auth" if path_kind == "file" else "src.interfaces.langgraph.auth:auth"
    loaded = official_auth._load_auth_obj(auth_path)
    loaded_module = sys.modules[loaded._authenticate_handler.__module__]
    thread, run = uuid4(), uuid4()
    binding = ThreadBinding(uuid4(), 1)

    async def metadata(requested):
        assert requested == thread
        return {"graph_schema_version": canonical_auth.GRAPH_SCHEMA_VERSION}, binding

    async def validate(requested):
        assert requested == binding

    monkeypatch.setattr(loaded_module, "_bound_thread_metadata", metadata)
    monkeypatch.setattr(loaded_module, "_revalidate_binding", validate)
    monkeypatch.setattr(official_auth, "get_auth_instance", lambda: loaded)
    monkeypatch.setenv("AGENT_SERVER_UI_TOKEN", "synthetic-loader-ui")
    ctx = SimpleNamespace(user=SimpleNamespace(identity="ui"), resource="threads", action="update")

    async def endpoint(request):
        value = {
            "thread_id": UUID(request.path_params["thread"]), "action": "interrupt",
            "metadata": {"run_ids": [UUID(request.path_params["run"])], "status": None},
        }
        if corruption == "cross-thread":
            value["thread_id"] = uuid4()
        if corruption == "cross-run":
            value["metadata"]["run_ids"] = [uuid4()]
        marker = canonical_auth.RUN_CANCEL_CONTEXT.set(None) if corruption == "absent" else None
        try:
            await official_auth.handle_event(ctx, value)
        finally:
            if marker is not None:
                canonical_auth.RUN_CANCEL_CONTEXT.reset(marker)
        return JSONResponse({"ok": True})

    app = Starlette(routes=[Route("/threads/{thread}/runs/{run}/cancel", endpoint, methods=["POST"])])
    app.add_middleware(RunRequestMiddleware)
    with TestClient(app, headers={"Authorization": "Bearer synthetic-loader-ui"}) as http:
        if corruption == "valid":
            SyncLangGraphClient(http).runs.cancel(str(thread), str(run), wait=True)
        else:
            rejected = http.post(f"/threads/{thread}/runs/{run}/cancel?wait=1")
            assert rejected.status_code == 403
            assert rejected.text == "Forbidden"
    assert loaded_module.RUN_CANCEL_CONTEXT is canonical_auth.RUN_CANCEL_CONTEXT
    assert canonical_auth.RUN_CANCEL_CONTEXT.get() is None


@pytest.mark.parametrize("order", [
    ("src.interfaces.langgraph.auth", "src.interfaces.langgraph.run_requests"),
    ("src.interfaces.langgraph.run_requests", "src.interfaces.langgraph.auth"),
])
def test_agent_child_environment_security_import_orders(tmp_path, order):
    (tmp_path / "sitecustomize.py").write_text(_EGRESS_GUARD, encoding="utf-8")
    root = Path(__file__).resolve().parents[3]
    code = r'''
import importlib, socket, sys
assert socket.socket.connect.__module__ == 'sitecustomize'
for name in sys.argv[1:]:
    importlib.import_module(name)
auth = importlib.import_module('src.interfaces.langgraph.auth')
requests = importlib.import_module('src.interfaces.langgraph.run_requests')
assert auth.RUN_CANCEL_CONTEXT is requests.RUN_CANCEL_CONTEXT
assert requests.RUN_CANCEL_CONTEXT.get() is None
assert callable(auth.allow_thread_update) and callable(requests.RunRequestMiddleware)
'''
    result = subprocess.run([sys.executable, "-c", code, *order], cwd=tmp_path,
        env={**_minimal_environment(), "PYTHONPATH": os.pathsep.join((str(tmp_path), str(root))),
             "WEB_TEST_ALLOWED_PORTS": ""},
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=30)
    assert result.returncode == 0, result.stderr


def test_actual_api_launch_wrapper_uses_guarded_interpreter_and_owned_cwd(tmp_path, monkeypatch):
    monkeypatch.setenv("WEB_TEST_ALLOWED_PORTS", "")
    captured = {}
    def spawn(*args, **kwargs):
        captured.update({"args": args, "kwargs": kwargs})
        return object()

    api_root = stack_support.API_ROOT
    guard = tmp_path / "guard"
    role_cwd = tmp_path / "api-role"
    argv = ["uv", "run", "--project", str(api_root), "python", "-c", "pass"]
    env = {**_minimal_environment(), "PHASE3_API_PORT": "12345", "DATABASE_URL": "postgresql://x:y@127.0.0.1:23456/db",
           "API_SERVER_TEST_ADMIN_URL": "synthetic-admin-marker", "PYTHONPATH": str(guard)}
    audit = []
    _start_guarded_child(spawn, (argv,), {"cwd": api_root, "env": env}, api_cwd=role_cwd, audit=audit)
    actual = captured["args"][0]
    child = captured["kwargs"]
    assert actual[:2] == [str(api_root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")), "-c"]
    assert child["cwd"] == role_cwd
    assert child["env"]["PYTHONPATH"].split(os.pathsep) == [str(guard), str(api_root)]
    assert "API_SERVER_TEST_ADMIN_URL" not in child["env"]
    assert child["env"]["WEB_TEST_ALLOWED_PORTS"] == "12345,23456"
    assert child["env"]["PYTHONUTF8"] == "1"
    assert child["env"]["PYTHONIOENCODING"] == "utf-8"


def test_owned_tail_capture_redacts_registered_canaries(tmp_path, monkeypatch):
    test_temp = tmp_path / "tmp"
    test_temp.mkdir()
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(test_temp))
    diagnostic = tmp_path / "owned-tails.log"
    monkeypatch.setenv("WEB_TEST_DIAGNOSTICS_FILE", str(diagnostic))
    secret = "synthetic-api-token-CANARY"
    password = "synthetic-db-password-CANARY"
    _remember_owned_secrets({"API_SERVER_AGENT_TOKEN": secret,
        "DATABASE_URL": f"postgresql://u:{password}@127.0.0.1:1234/db"})
    source = test_temp / "api.log"
    source.write_bytes(b"x" * 300000 + b"\n\xff" + f"RuntimeError: dependency failed {secret} {password} https://secret.example/path {test_temp}".encode("utf-8"))
    _capture_owned_file("API startup", source)
    safe = (tmp_path / "owned-api-startup.log").read_text(encoding="utf-8")
    assert "RuntimeError: dependency failed" in safe
    assert secret not in safe and password not in safe and "https://" not in safe and str(test_temp) not in safe


def test_owned_timeout_streams_are_retained_and_redacted(tmp_path, monkeypatch):
    test_temp = tmp_path / "tmp"
    test_temp.mkdir()
    monkeypatch.setattr(tempfile, "gettempdir", lambda: str(test_temp))
    monkeypatch.setenv("WEB_TEST_DIAGNOSTICS_FILE", str(tmp_path / "owned-tails.log"))
    secret = "synthetic-timeout-token-CANARY"
    _remember_owned_secrets({"API_SERVER_AGENT_TOKEN": secret})
    error = subprocess.TimeoutExpired(
        "synthetic-helper", 1,
        output=f"stdout driver error {secret} {test_temp}".encode(),
        stderr=b"\xff" + f"stderr migration error {secret} https://secret.example/path".encode(),
    )
    _capture_api_helper_timeout(error)
    files = list(tmp_path.glob("owned-*.log"))
    output = "\n".join(path.read_text(encoding="utf-8") for path in files)
    assert "stdout driver error" in output and "stderr migration error" in output
    assert secret not in output and str(test_temp) not in output and "https://" not in output


def test_api_isolation_does_not_read_dotenv_or_initialize_providers(tmp_path):
    api_root = Path(__file__).resolve().parents[3]
    python = api_root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    code = r'''
import builtins
import pathlib
import socket
import sys
import os
assert os.environ.get('WEB_TEST_GUARD_LOADED') == '1'
assert 'sitecustomize' in sys.modules and socket.socket.connect.__module__ == 'sitecustomize'
original_open = builtins.open
original_path_open = pathlib.Path.open
def checked_open(file, *args, **kwargs):
    if pathlib.Path(file).name in {'.env', '.env.bailian.local'}:
        raise AssertionError('private dotenv read')
    return original_open(file, *args, **kwargs)
def checked_path_open(path, *args, **kwargs):
    if path.name in {'.env', '.env.bailian.local'}:
        raise AssertionError('private dotenv read')
    return original_path_open(path, *args, **kwargs)
builtins.open = checked_open
pathlib.Path.open = checked_path_open
def blocked_connect(*args, **kwargs):
    raise AssertionError('unexpected provider or network initialization')
socket.socket.connect = blocked_connect
from src.interfaces.api.app_factory import create_app
assert 'src.interfaces.api.main' not in sys.modules
from src.infrastructure.config.settings import Settings
settings = Settings(
    _env_file=None, database_url='postgresql+psycopg://fixture:fixture@127.0.0.1:1/fixture',
    api_server_public_token='fixture-public', api_server_tauri_token='fixture-tauri',
    api_server_agent_token='fixture-agent', api_server_data_dir=sys.argv[1],
    api_server_allowed_origins=('http://localhost:3000',),
    dashscope_api_key=None, mineru_token=None, qdrant_api_key=None,
    knowledge_mineru_proxy_url=None,
    knowledge_mineru_cdn_addresses=(),
)
assert not settings.knowledge_ingestion_configured
assert not settings.knowledge_bailian_configured
app = create_app(settings)
assert app.state.knowledge_integrations is None
'''
    environment = {
        **_minimal_environment(), "HF_HUB_OFFLINE": "1",
        "PYTHONPATH": os.pathsep.join((os.environ["PYTHONPATH"], str(api_root))),
        "MINERU_TOKEN": "synthetic-ignored", "OPENAI_API_KEY": "synthetic-ignored",
        "OPENROUTER_API_KEY": "synthetic-ignored", "DASHSCOPE_API_KEY": "synthetic-ignored",
        "QDRANT_API_KEY": "synthetic-ignored",
    }
    completed = subprocess.run(
        [str(python), "-c", code, str(tmp_path)], cwd=tmp_path,
        env=environment, capture_output=True, text=True, timeout=60,
    )
    assert completed.returncode == 0, completed.stderr


def _calls(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def _start_guarded_child(original_popen, args, kwargs, *, api_cwd: Path, audit: list):
    kwargs = dict(kwargs)
    if kwargs.get("env") is not None:
        kwargs["env"] = dict(kwargs["env"])
        if "PHASE0_CONTROL_TOKEN" in kwargs["env"]:
            kwargs["env"]["AGENT_SERVER_CONTROL_TOKEN"] = kwargs["env"]["PHASE0_CONTROL_TOKEN"]
        _remember_owned_secrets(kwargs["env"])
        kwargs["env"] = _guarded_child_environment(kwargs["env"])
        child = kwargs["env"]
        role = "agent" if "PHASE0_INTERNAL_TOKEN" in child else "api" if "PHASE3_API_PORT" in child else "orchestrator"
        if role == "api" or "PHASE3_TEST_ADMIN_URL" in child or "PHASE3_TEST_DATABASE_URL" in child:
            argv, kwargs = _adapt_api_launch(args[0], kwargs, api_root=stack_support.API_ROOT, role_cwd=api_cwd)
            args = (argv, *args[1:])
        audit.append({"role": role, "ports": child["WEB_TEST_ALLOWED_PORTS"],
                      "database_url": "DATABASE_URL" in child,
                      "admin_alias": any(key in child for key in (
                          "API_SERVER_TEST_ADMIN_URL", "PHASE3_TEST_ADMIN_URL", "PHASE3_TEST_DATABASE_URL"))})
        owned = set(filter(None, os.environ.get("WEB_TEST_ALLOWED_PORTS", "").split(",")))
        owned.update(filter(None, child["WEB_TEST_ALLOWED_PORTS"].split(",")))
        os.environ["WEB_TEST_ALLOWED_PORTS"] = ",".join(sorted(owned, key=int))
    return original_popen(*args, **kwargs)


class OwnedDiagnosticCaptureError(RuntimeError):
    pass


def _capture_owned_tail(label: str, text: str) -> None:
    """Save only sanitized test-owned output before the stack removes its root."""
    try:
        diagnostic = Path(os.environ["WEB_TEST_DIAGNOSTICS_FILE"]).resolve()
        test_temp = Path(tempfile.gettempdir()).resolve()
        if diagnostic.name != "owned-tails.log" or diagnostic.parent != test_temp.parent:
            raise ValueError("unexpected test diagnostic destination")
        repo_root = Path(__file__).resolve().parents[5]
        safe = _redact_owned_output(
            text, secrets=_OWNED_SECRETS,
            private_prefixes=(str(repo_root), str(Path.home()), str(test_temp)),
        )
        name = _OWNED_LOG_FILES.get(label)
        if name is None:
            raise ValueError("unexpected test diagnostic source")
        with diagnostic.with_name(name).open("a", encoding="utf-8") as output:
            output.write(safe + "\n")
    except Exception as error:
        raise OwnedDiagnosticCaptureError("test-owned diagnostic capture failed") from error


def _capture_owned_file(label: str, path: Path) -> None:
    try:
        resolved = path.resolve()
        test_temp = Path(tempfile.gettempdir()).resolve()
        if not resolved.is_relative_to(test_temp):
            raise ValueError("refusing to read a non-test log")
        with resolved.open("rb") as source:
            source.seek(0, os.SEEK_END)
            offset = max(0, source.tell() - 262144)
            source.seek(offset)
            raw = source.read(262144)
        if offset:
            # Drop a partial first line so a clipped credential cannot escape
            # exact-value redaction at the tail boundary.
            raw = raw.partition(b"\n")[2]
        text = raw.decode("utf-8", errors="replace")
        _capture_owned_tail(label, text)
    except Exception as error:
        raise OwnedDiagnosticCaptureError("test-owned diagnostic capture failed") from error


def _capture_api_helper_timeout(error: subprocess.TimeoutExpired) -> None:
    _capture_owned_tail("API database helper timeout", str(error))
    for label, stream in (("stdout", error.stdout), ("stderr", error.stderr)):
        if stream is not None:
            text = stream.decode("utf-8", errors="replace") if isinstance(stream, bytes) else str(stream)
            _capture_owned_tail(f"API database helper timeout {label}", text)


@pytest.fixture(scope="module")
def isolated_web_stack(tmp_path_factory, request):
    # pytest tears down this module-scoped owner before changing its indirect
    # parameter; missing-key assembly never mutates a running configured stack.
    with pytest.MonkeyPatch.context() as monkeypatch:
        yield from _isolated_web_stack(
            tmp_path_factory.mktemp("web-stack"), monkeypatch,
            search_key="" if getattr(request, "param", None) == "missing_key" else FIXTURE_KEY,
        )


def _isolated_web_stack(tmp_path, monkeypatch, *, search_key=FIXTURE_KEY):
    log = tmp_path / "probe.jsonl"
    monkeypatch.setenv("WEB_TOOL_E2E_FIXTURE", "1")
    monkeypatch.setenv("WEB_TOOL_E2E_LOG", str(log))
    monkeypatch.setenv("DEEPSEEK_API_KEY", FIXTURE_KEY)
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", search_key)
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-openai")
    monkeypatch.setenv("LANGSMITH_API_KEY", "")
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    # The helper's API bootstrap normally imports the application with its
    # private dotenv defaults. Construct the same app with explicit isolated
    # settings instead; no knowledge-provider operation belongs to this test.
    origin = os.environ.get("WEB_TEST_BROWSER_ORIGIN")
    cors_setting = f"api_server_allowed_origins={(origin,)!r}, " if origin else ""
    bootstrap = (
        "import sys, socket\n"
        "assert 'sitecustomize' in sys.modules and socket.socket.connect.__module__ == 'sitecustomize'\n"
        + stack_support._API_SERVER_BOOTSTRAP
    ).replace(
        "from src.interfaces.api.main import app",
        "from src.interfaces.api.app_factory import create_app\n"
        "from src.infrastructure.config.settings import Settings\n"
        "app = create_app(Settings(_env_file=None, " + cors_setting + "mineru_token=None, "
        "dashscope_api_key=None, "
        "qdrant_api_key=None, knowledge_mineru_proxy_url=None, "
        "knowledge_mineru_cdn_addresses=()))",
    )
    monkeypatch.setattr(stack_support, "_API_SERVER_BOOTSTRAP", bootstrap)
    monkeypatch.setattr(stack_support, "running_agent_server", _start_agent_without_admin)
    guard_dir = tmp_path / "preimport-guard"
    guard_dir.mkdir()
    api_cwd = tmp_path / "api-role"
    api_cwd.mkdir()
    (guard_dir / "sitecustomize.py").write_text(_EGRESS_GUARD, encoding="utf-8")
    original_popen = subprocess.Popen
    original_run = subprocess.run
    audit = []

    def guarded_run(*args, **kwargs):
        command = args[0] if args else ()
        is_api_helper = (isinstance(command, (list, tuple)) and len(command) == 7
                         and command[1:4] == ["run", "--project", str(stack_support.API_ROOT)])
        try:
            result = original_run(*args, **kwargs)
        except subprocess.TimeoutExpired as error:
            if is_api_helper:
                _capture_api_helper_timeout(error)
            raise
        if is_api_helper and result.returncode:
            _capture_owned_tail("API database helper failure", f"{result.stdout or ''}\n{result.stderr or ''}")
        return result

    def guarded_popen(*args, **kwargs):
        return _start_guarded_child(original_popen, args, kwargs, api_cwd=api_cwd, audit=audit)

    original_api_stop = stack_support.TestApiServer.stop
    original_agent_stop = process_support.TestAgentServer.stop

    def api_stop(server):
        try:
            return original_api_stop(server)
        finally:
            _capture_owned_file("API startup", Path(server.log_stream.name))

    def agent_stop(server):
        try:
            return original_agent_stop(server)
        finally:
            _capture_owned_file("Agent startup", server.output_path)

    monkeypatch.setattr(stack_support.TestApiServer, "stop", api_stop)
    monkeypatch.setattr(process_support.TestAgentServer, "stop", agent_stop)
    monkeypatch.setattr(subprocess, "run", guarded_run)
    monkeypatch.setattr(subprocess, "Popen", guarded_popen)
    test_environment = {
        **_minimal_environment(),
        "PYTHONPATH": str(guard_dir),
        "LANGCHAIN_TRACING_V2": "false", "DO_NOT_TRACK": "1",
        "ANONYMIZED_TELEMETRY": "false", "LANGSMITH_TRACING": "false",
        **{key: os.environ[key] for key in (
            "API_SERVER_TEST_ADMIN_URL", "WEB_TOOL_E2E_FIXTURE", "WEB_TOOL_E2E_LOG",
            "DEEPSEEK_API_KEY", "DEEPSEEK_SEARCH_API_KEY", "OPENAI_API_KEY",
            "LANGSMITH_API_KEY", "HF_HUB_OFFLINE", "WEB_TEST_DIAGNOSTICS_FILE",
            "WEB_TEST_BROWSER_ORIGIN", "WEB_TEST_BROWSER_RUN_ID",
        ) if key in os.environ},
    }
    admin_url = test_environment.get("API_SERVER_TEST_ADMIN_URL")
    if admin_url is None:
        pytest.skip("the hermetic runner owns the disposable test database")
    database_port = urlsplit(admin_url).port
    with patch.dict(os.environ, test_environment, clear=True):
        try:
            with running_workspace_runtime_stack(tmp_path, approval=True) as stack:
                yield stack, log, audit, database_port
        finally:
            for label, source in (("Model construction and invocation evidence", log.with_suffix(".models.jsonl")),
                                  ("Web transport evidence", log)):
                if source.is_file():
                    _capture_owned_file(label, source)


def test_isolated_stack_startup_only(isolated_web_stack):
    stack, log, audit, database_port = isolated_web_stack
    assert stack.api.process.poll() is None and stack.agent.process.poll() is None
    api = next(item for item in audit if item["role"] == "api")
    agent = next(item for item in audit if item["role"] == "agent")
    assert api["database_url"] and not api["admin_alias"]
    assert not agent["database_url"] and not agent["admin_alias"]
    assert {int(port) for port in api["ports"].split(",")} == {urlsplit(stack.api.url).port, database_port}
    assert {int(port) for port in agent["ports"].split(",")} == {urlsplit(stack.api.url).port, stack.agent.port}
    assert _calls(log) == []


@pytest.mark.parametrize("approve", [True, False])
def test_search_fetch_approval_resume_roundtrip(isolated_web_stack, approve):
        stack, log, _audit, _database_port = isolated_web_stack
        offset = len(_calls(log))
        workspace = stack.create_workspace()
        thread = str(stack.create_bound_thread(workspace))
        client = get_sync_client(
            url=stack.agent.url, headers={"Authorization": f"Bearer {stack.agent.ui_token}"}
        )
        first = client.runs.wait(
            thread, "agent",
            input={"messages": [{"role": "user", "content": "fixture web roundtrip"}]},
            context={"web_access_enabled": True, "model": "deepseek:deepseek-flash"},
            durability="sync",
        )
        assert "__error__" not in first, first
        state = client.threads.get_state(thread)
        initial_frozen = state["values"]["effective_run_context"]
        assert _calls(log)[offset:] == []
        for operation in (["search", "fetch"] if approve else ["search"]):
            interrupt = next(i for task in state["tasks"] for i in task.get("interrupts", []))
            result = client.runs.wait(
                thread, "agent",
                command={"resume": {interrupt["id"]: {"decisions": [
                    {"type": "approve" if approve else "reject"}
                ]}}},
                durability="sync",
                **({"raise_error": False} if operation == "fetch" else {}),
            )
            assert "__error__" not in result, result
            state = client.threads.get_state(thread)
            assert state["values"]["effective_run_context"] == initial_frozen
            assert [call["operation"] for call in _calls(log)[offset:]] == (
                ["search"] if operation == "search" and approve else
                ["search", "fetch"] if approve else []
            )
        assert not list((stack.test_root / "sandbox-provider").glob("*.json"))
        if approve:
            messages = state["values"]["messages"]
            artifacts = [m["artifact"] for m in messages if m.get("type") == "tool"]
            assert [item["result"]["operation"] for item in artifacts] == ["search", "fetch"]


def _client(stack):
    return get_sync_client(url=stack.agent.url, api_key=None,
        headers={"Authorization": f"Bearer {stack.agent.ui_token}"})


def _pending(state):
    return [item for task in state["tasks"] for item in task.get("interrupts", [])]


def _begin(stack, prompt, *, enabled=True, thread=None, model="deepseek:deepseek-flash"):
    if thread is None:
        thread = str(stack.create_bound_thread(stack.create_workspace()))
    client = _client(stack)
    result = client.runs.wait(thread, "agent", input={"messages": [{"role": "user", "content": prompt}]},
        context={"web_access_enabled": enabled, "model": model}, durability="sync")
    assert "__error__" not in result, result
    return client, thread, client.threads.get_state(thread)


def _command(interrupt, *, approve=True):
    return {"id": 1, "method": "input.respond", "params": {
        "namespace": [], "interrupt_id": interrupt["id"], "response": {"decisions": [
            {"type": "approve" if approve else "reject"}
            for _ in interrupt["value"]["action_requests"]
        ]},
    }}


def _post_command(stack, thread, command):
    return httpx.post(f"{stack.agent.url}/threads/{thread}/commands", json=command,
        headers={"Authorization": f"Bearer {stack.agent.ui_token}"}, timeout=40)


def _respond(stack, client, thread, interrupt, *, approve=True):
    previous = {run["run_id"] for run in client.runs.list(thread)}
    command = _command(interrupt, approve=approve)
    response = _post_command(stack, thread, command)
    assert response.status_code == 200, response.text
    resumed = next(run for run in client.runs.list(thread) if run["run_id"] not in previous)
    result = client.runs.join(thread, resumed["run_id"])
    assert "__error__" not in result, result
    return client.threads.get_state(thread), command


def _profile(stack, profile):
    headers = {"Authorization": f"Bearer {stack.agent.control_token}"}
    url = f"{stack.agent.url}/application/permission-profile"
    current = httpx.get(url, headers=headers, timeout=10)
    assert current.status_code == 200, current.text
    if current.json()["record"]["profile"] != profile:
        result = httpx.put(url, headers=headers, timeout=20, json={
            "profile": profile, "expectedRevision": current.json()["record"]["revision"],
        })
        assert result.status_code == 200, result.text


def _attempts(stack, thread):
    runtime = get_sync_client(url=stack.agent.url, api_key=None,
        headers={"Authorization": f"Bearer {stack.runtime_token}"})
    return [item["value"] for item in runtime.store.search_items(
        ["approval", "execution-attempts", thread], limit=100)["items"]]


def _wait_for(predicate, *, timeout=15):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        result = predicate()
        if result:
            return result
        time.sleep(.05)
    raise AssertionError("owned asynchronous condition did not complete")


def test_search_fetch_approval_resume_roundtrip_modes(isolated_web_stack):
    stack, log, _, _ = isolated_web_stack
    for profile in ("ask_user", "auto_review", "full_access"):
        _profile(stack, profile)
        for enabled in (False, True):
            for operation in ("search", "fetch"):
                offset = len(_calls(log))
                client, thread, state = _begin(stack, f"web:{operation}", enabled=enabled)
                assert state["values"]["effective_run_context"]["webAccessEnabled"] is enabled
                if enabled and profile == "ask_user":
                    assert len(_pending(state)) == 1 and len(_calls(log)) == offset
                    state, _ = _respond(stack, client, thread, _pending(state)[0])
                else:
                    assert not _pending(state)
                assert [call["operation"] for call in _calls(log)[offset:]] == ([operation] if enabled else [])
                if not enabled:
                    assert any(message.get("content") == "WEB_ACCESS_DISABLED"
                        for message in state["values"]["messages"])
                assert all(attempt["state"] == "completed" for attempt in _attempts(stack, thread))
    _profile(stack, "auto_review")
    for scenario, expected in (("deny", "denied"), ("failure", "failed"), ("timeout", "timed_out")):
        offset = len(_calls(log))
        _, thread, state = _begin(stack, f"web:search review:{scenario}")
        assert not _pending(state) and len(_calls(log)) == offset
        assert [item["status"] for item in state["values"]["review_attempts"]] == [expected]
        assert _attempts(stack, thread) == []
    _profile(stack, "full_access")
    for prompt in ("web:search web:invalid", "web:fetch web:private"):
        offset = len(_calls(log))
        _, thread, state = _begin(stack, prompt)
        assert not _pending(state) and len(_calls(log)) == offset
        assert _attempts(stack, thread) == []
    assert not list((stack.test_root / "sandbox-provider").glob("*.json"))


def test_web_parallel_claim_cancel_and_scope_isolation(isolated_web_stack):
    stack, log, _, _ = isolated_web_stack
    _profile(stack, "ask_user")
    offset = len(_calls(log))
    client, thread, state = _begin(stack, "web:parallel")
    interrupt = _pending(state)[0]
    assert len(interrupt["value"]["action_requests"]) == 2
    _, other, other_state = _begin(stack, "web:search")
    assert _post_command(stack, other, _command(interrupt)).status_code == 422
    previous = {run["run_id"] for run in client.runs.list(thread)}
    with ThreadPoolExecutor(max_workers=2) as workers:
        results = list(workers.map(lambda _: _post_command(stack, thread, _command(interrupt)).status_code, range(2)))
    assert sorted(results) == [200, 409]
    resumed = next(run for run in client.runs.list(thread) if run["run_id"] not in previous)
    client.runs.join(thread, resumed["run_id"])
    assert [item["operation"] for item in _calls(log)[offset:]] == ["search", "search"]
    attempts = _attempts(stack, thread)
    assert len(attempts) == 2 and len({item["permitId"] for item in attempts}) == 2
    assert all(item["identity"]["threadId"] == thread for item in attempts)
    assert _attempts(stack, other) == []
    _respond(stack, client, other, _pending(other_state)[0], approve=False)
    for scenario, expected in (("", "completed"), ("web:disconnect", "unknown")):
        offset = len(_calls(log))
        client, replay, state = _begin(stack, f"web:replay {scenario}")
        for _ in range(2):
            state, command = _respond(stack, client, replay, _pending(state)[0])
        assert len(_calls(log)) == offset + 1
        assert _post_command(stack, replay, command).status_code == 409
        assert len(_calls(log)) == offset + 1
        assert [item["state"] for item in _attempts(stack, replay)] == [expected]
        assert any("EXECUTION_RESULT_UNKNOWN" in str(item.get("content", ""))
            for item in state["values"]["messages"])
    offset = len(_calls(log))
    client, slow, state = _begin(stack, "web:fetch web:slow")
    command = _command(_pending(state)[0])
    previous = {run["run_id"] for run in client.runs.list(slow)}
    assert _post_command(stack, slow, command).status_code == 200
    _wait_for(lambda: len(_calls(log)) == offset + 1)
    assert [item["state"] for item in _attempts(stack, slow)] == ["claimed"]
    assert _post_command(stack, slow, command).status_code == 409
    active = next(run for run in client.runs.list(slow) if run["run_id"] not in previous)
    client.runs.cancel(slow, active["run_id"], wait=True, action="interrupt")
    _wait_for(lambda: _attempts(stack, slow)[0]["state"] == "unknown")
    assert len(_calls(log)) == offset + 1
    assert _post_command(stack, slow, command).status_code == 409
    assert len(_calls(log)) == offset + 1
    assert not list((stack.test_root / "sandbox-provider").glob("*.json"))


def test_frozen_intent_after_interrupt_and_new_run(isolated_web_stack):
    stack, log, _, _ = isolated_web_stack
    _profile(stack, "ask_user")
    client, thread, state = _begin(stack, "fixture web frozen roundtrip")
    frozen = state["values"]["effective_run_context"]
    offset = len(_calls(log))
    _profile(stack, "full_access")
    for _ in range(2):
        state, _ = _respond(stack, client, thread, _pending(state)[0])
        assert state["values"]["effective_run_context"] == frozen
    assert [item["operation"] for item in _calls(log)[offset:]] == ["search", "fetch"]
    offset = len(_calls(log))
    _, _, state = _begin(stack, "web:search next run disabled", enabled=False, thread=thread)
    assert not _pending(state) and len(_calls(log)) == offset
    current = state["values"]["effective_run_context"]
    assert current["logicalRunId"] != frozen["logicalRunId"]
    assert current["webAccessEnabled"] is False and current["permissionProfile"] == "full_access"
    _, _, state = _begin(stack, "fixture web independent main model", thread=thread, model="openai:gpt-6-luna")
    assert [item["operation"] for item in _calls(log)[offset:]] == ["search", "fetch"]
    models = _calls(log.with_suffix(".models.jsonl"))
    invocations = [item for item in models if item["event"] == "invocation"]
    assert any(item["model"] == "openai:gpt-6-luna" for item in invocations)
    assert any(item["model"] == "deepseek:deepseek-flash" for item in invocations)
    assert all(item["shared_deepseek_key"] for item in invocations)
    assert not any(item["inspection_credentials"] for item in invocations)
    assert all(item["assembly_role"] == "execution" for item in invocations)
    assert any(item["event"] == "construction" and item["assembly"]["role"] == "inspection" for item in models)
    own_invocations = [item for item in invocations if item["thread_id"] == thread]
    assert {item["plugin_scope_ref"] for item in own_invocations} == {
        frozen["pluginScopeRef"], current["pluginScopeRef"],
        state["values"]["effective_run_context"]["pluginScopeRef"],
    }
    physical_runs = {run["run_id"] for run in client.runs.list(thread)}
    assert all(item["run_id"] in physical_runs for item in own_invocations)
    assert FIXTURE_KEY not in json.dumps(state)
    assert not list((stack.test_root / "sandbox-provider").glob("*.json"))


@pytest.mark.parametrize("isolated_web_stack", ["missing_key"], indirect=True)
def test_search_fetch_approval_resume_roundtrip_missing_key(isolated_web_stack):
    stack, log, _, _ = isolated_web_stack
    for profile in ("ask_user", "auto_review", "full_access"):
        _profile(stack, profile)
        for operation in ("search", "fetch"):
            _, thread, state = _begin(stack, f"web:{operation} missing credential")
            assert not _pending(state) and _calls(log) == []
            assert _attempts(stack, thread) == []
            assert any(message.get("content") == "not_configured" for message in state["values"]["messages"])
    assert not list((stack.test_root / "sandbox-provider").glob("*.json"))


def test_web_browser_against_official_stack(isolated_web_stack, tmp_path):
    stack, log, _, _ = isolated_web_stack
    _profile(stack, "ask_user")
    workspace = stack.create_workspace(name="Web search browser workspace")
    desktop = Path(__file__).resolve().parents[4] / "desktop"
    assert not [path.name for path in desktop.glob(".env*") if path.is_file()], "Desktop dotenv filename present"
    origin = os.environ["WEB_TEST_BROWSER_ORIGIN"]
    run_id = os.environ["WEB_TEST_BROWSER_RUN_ID"]
    assert len(run_id) == 32 and all(character in "0123456789abcdef" for character in run_id)
    parsed = urlsplit(origin)
    assert parsed.scheme == "http" and parsed.hostname == "127.0.0.1" and parsed.port
    output_dir = tmp_path / "browser-output"
    dist = desktop / ".next" / f"e2e-web-tools-{run_id}"
    assert dist.resolve().is_relative_to(desktop.resolve()) and not dist.exists()
    dist.mkdir(parents=True)
    test_config = desktop / f"tsconfig.web-tools-{run_id}.json"
    assert not test_config.exists()
    test_config.write_text(json.dumps({"extends": "./tsconfig.json", "include": [
        "next-env.d.ts", "src/**/*.ts", "src/**/*.tsx"], "exclude": ["node_modules"]}), encoding="utf-8")
    # Next rewrites this generated project file even with a private tsconfig.
    # Keep an owned backup for cleanup only after all job descendants exit.
    next_env = desktop / "next-env.d.ts"
    next_env_backup = Path(os.environ["WEB_TEST_DIAGNOSTICS_FILE"]).with_name("next-env-before.bin")
    next_env_backup.write_bytes(next_env.read_bytes())
    node = {**_minimal_environment(), "WEB_TOOLS_E2E": "1",
        "E2E_FRONTEND_PORT": str(parsed.port), "NEXT_TELEMETRY_DISABLED": "1",
        "NEXT_DIST_DIR": f".next/e2e-web-tools-{run_id}", "E2E_OUTPUT_DIR": str(output_dir),
        "COMPOSER_E2E_TSCONFIG": test_config.name,
        "NODE_OPTIONS": "--max-old-space-size=2048",
        "RAYON_NUM_THREADS": "1",
        "NEXT_PUBLIC_E2E_AGENT_SERVER_URL": stack.agent.url,
        "NEXT_PUBLIC_E2E_AGENT_SERVER_TOKEN": stack.agent.ui_token,
        "NEXT_PUBLIC_E2E_API_SERVER_URL": stack.api.url,
        "NEXT_PUBLIC_E2E_API_PUBLIC_TOKEN": stack.api.public_token,
    }
    forbidden = {stack.runtime_token, stack.agent.internal_token, stack.agent.control_token,
                 stack.api.agent_token, stack.api.tauri_token, str(workspace.workspace_root)}
    assert not any(value in json.dumps(node) for value in forbidden)
    assert not any(name in node for name in ("DATABASE_URL", "API_SERVER_TEST_ADMIN_URL",
        "AGENT_SERVER_RUNTIME_TOKEN", "AGENT_SERVER_CONTROL_TOKEN", "API_SERVER_AGENT_TOKEN",
        "OPENAI_API_KEY", "DEEPSEEK_API_KEY", "DEEPSEEK_SEARCH_API_KEY"))
    _remember_owned_secrets({"AGENT_SERVER_UI_TOKEN": stack.agent.ui_token,
                             "API_SERVER_PUBLIC_TOKEN": stack.api.public_token})
    pnpm = shutil.which("pnpm.cmd" if os.name == "nt" else "pnpm")
    assert pnpm, "installed pnpm is required"
    output = tmp_path / "browser-process.log"
    artifact_root = Path.home() / ".codex" / "artifacts" / f"web-tools-{uuid4().hex}"
    artifact_root.mkdir(parents=True, exist_ok=False)
    private_text = {value for value in (
        *_OWNED_SECRETS, os.environ.get("API_SERVER_TEST_ADMIN_URL"), str(stack.test_root),
        str(workspace.workspace_root), str(Path.home()), str(Path(__file__).resolve().parents[5]),
        tempfile.gettempdir(),
    ) if value}
    private_variants = {variant for value in private_text
        for variant in (value, value.replace("\\", "/"), value.replace("\\", "\\\\"))}
    try:
        with output.open("wb") as stream:
            result = subprocess.run([pnpm, "exec", "playwright", "test", "--config",
                "playwright.responses.config.ts", "tests/e2e/web-search.spec.ts"],
                cwd=desktop, env=node, stdout=stream, stderr=subprocess.STDOUT,
                timeout=810, creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0)
    finally:
        _capture_owned_file("Browser process", output)
        for source in output_dir.rglob("*") if output_dir.exists() else ():
            if not source.is_file() or source.suffix not in {".png", ".zip"}:
                continue
            destination = artifact_root / source.relative_to(output_dir)
            destination.parent.mkdir(parents=True, exist_ok=True)
            if source.suffix == ".png":
                image_bytes = source.read_bytes()
                assert not any(value.encode("utf-8") in image_bytes for value in private_variants), "private token in browser image"
                shutil.copy2(source, destination)
            else:
                with ZipFile(source) as original, ZipFile(destination, "w") as sanitized:
                    for entry in original.infolist():
                        data = original.read(entry)
                        try:
                            text = data.decode("utf-8")
                        except UnicodeDecodeError:
                            pass  # Images and other binary trace resources stay unchanged.
                        else:
                            for value in sorted(private_variants, key=len, reverse=True):
                                text = text.replace(value, "[PRIVATE-TEST-VALUE]")
                            data = text.encode("utf-8")
                        assert not any(value.encode("utf-8") in data or value in entry.filename
                            for value in private_variants), "private value survived browser trace sanitization"
                        sanitized.writestr(entry, data)
        manifest = Path(os.environ["WEB_TEST_DIAGNOSTICS_FILE"]).with_name("browser-artifact-root.txt")
        manifest.write_text(str(artifact_root), encoding="utf-8")
    assert result.returncode == 0, "owned Playwright browser flow failed; see sanitized browser diagnostics"
    assert [call["operation"] for call in _calls(log)] == ["fetch", "fetch", "search", "fetch", "fetch", "fetch"]
    client = _client(stack)
    threads = client.threads.search(metadata={"workspace_id": str(workspace.workspace_id)})
    attempts = [attempt for thread in threads for attempt in _attempts(stack, thread["thread_id"])]
    assert sum(attempt["state"] == "unknown" for attempt in attempts) == 1
    assert any(attempt["resultStatus"] == "tool_error" for attempt in attempts)
    assert not list((stack.test_root / "sandbox-provider").glob("*.json"))
