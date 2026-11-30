"""Disposable HTTP stack for deterministic Workspace-runtime integration tests.

The helper deliberately starts the API as a separate child process.  Agent
tests only use its public HTTP contracts; they never import API application
code or point at an operator database.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

import httpx
import pytest
from e2b import FileNotFoundException, FileType
from langgraph.store.memory import InMemoryStore
from langgraph_sdk import get_sync_client

from src.agent.workspace.api_server_client import ApiServerWorkspaceClient
from src.agent.workspace.environment import WorkspaceRuntimeEnvironment
from src.agent.workspace.resolver import WorkspaceRuntimeResolver
from src.agent.workspace.sandbox.lifecycle import WorkspaceSandboxLifecycle
from src.agent.workspace.sandbox.template import TemplateIdentity
from src.agent.workspace.sandbox.repository import SandboxStoreRepository
from src.agent.workspace.session import WorkspaceExecutionSession
from src.agent.workspace.thread_client import AgentRuntimeThreadClient
from src.agent.workspace.filesystem.helper import (
    MANIFEST_HELPER_MODE_COMMAND,
    MANIFEST_HELPER_PATH,
    MANIFEST_HELPER_ROOT,
)
from src.agent.workspace.filesystem.sync import (
    MANIFEST_HELPER_COMMAND,
    WORKSPACE_OWNERSHIP_COMMAND,
    WorkspaceSynchronizer,
)
from tests.support.agent_server_process import (
    TestAgentServer, _OwnedProcess, _capture_windows_process_tree,
    _extend_windows_process_tree, _stop_process_tree, running_agent_server,
)


AGENT_ROOT = Path(__file__).resolve().parents[2]
API_ROOT = AGENT_ROOT
DB_NAME_PATTERN = re.compile(r"api_server_test_[0-9a-f]{32}")
STARTUP_TIMEOUT_SECONDS = 30.0

_API_SERVER_BOOTSTRAP = """
import asyncio
import os
import sys

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

import uvicorn
from src.interfaces.api.main import app

if os.environ.get("PHASE3_TEST_INJECT_APPLY_CRASH") == "1":
    from datetime import timedelta

    from src.interfaces.api.dependencies import get_workspace_service
    from src.modules.workspaces.service import WorkspaceService
    from src.modules.workspaces.filesystem.apply_journal import (
        WorkspaceApplyError,
        WorkspaceApplyExecutor,
    )

    class _RaisesAfterFirstMutation(WorkspaceApplyExecutor):
        def apply(self, root, changeset_id, operation):
            super().apply(root, changeset_id, operation)
            raise WorkspaceApplyError("test-owned injected interruption")

    app.dependency_overrides[get_workspace_service] = lambda: WorkspaceService(
        app.state.session_factory,
        app.state.api_server_data_dir,
        workspace_intent_ttl=timedelta(seconds=app.state.workspace_intent_ttl_seconds),
        apply_executor=_RaisesAfterFirstMutation(),
    )

config = uvicorn.Config(
    app,
    host="127.0.0.1",
    port=int(os.environ["PHASE3_API_PORT"]),
    log_level="warning",
)
server = uvicorn.Server(config)
with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:
    runner.run(server.serve())
"""


def _reserve_loopback_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", 0))
        return int(listener.getsockname()[1])


def _sibling_database_url(admin_url: str, database_name: str) -> str:
    parsed = urlsplit(admin_url)
    if (
        parsed.scheme != "postgresql+psycopg"
        or parsed.hostname != "127.0.0.1"
        or parsed.path not in {"/postgres", "/template1"}
        or not DB_NAME_PATTERN.fullmatch(database_name)
    ):
        raise ValueError("Phase 3 integration tests require loopback maintenance PostgreSQL")
    return urlunsplit(
        (parsed.scheme, parsed.netloc, f"/{database_name}", parsed.query, parsed.fragment)
    )


def _run_api_python(code: str, **environment: str) -> None:
    result = subprocess.run(
        [shutil.which("uv") or "uv", "run", "--project", str(API_ROOT), "python", "-c", code],
        cwd=API_ROOT,
        env={**os.environ, **environment},
        check=False,
        capture_output=True,
        text=True,
        timeout=60,
    )
    if result.returncode != 0:
        raise RuntimeError("test-owned API database helper failed")


def _create_database(admin_url: str, database_name: str) -> None:
    _run_api_python(
        """
import os
from sqlalchemy import create_engine, text

name = os.environ["PHASE3_TEST_DATABASE_NAME"]
engine = create_engine(os.environ["PHASE3_TEST_ADMIN_URL"], isolation_level="AUTOCOMMIT")
try:
    with engine.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
finally:
    engine.dispose()
""",
        PHASE3_TEST_ADMIN_URL=admin_url,
        PHASE3_TEST_DATABASE_NAME=database_name,
    )


def _migrate_database(database_url: str) -> None:
    _run_api_python(
        """
import os
from alembic import command
from alembic.config import Config

config = Config("alembic.ini")
config.set_main_option("sqlalchemy.url", os.environ["PHASE3_TEST_DATABASE_URL"])
command.upgrade(config, "head")
""",
        PHASE3_TEST_DATABASE_URL=database_url,
    )


def _drop_database(admin_url: str, database_name: str) -> None:
    if not DB_NAME_PATTERN.fullmatch(database_name):
        raise ValueError("refusing to remove a non-test database")
    _run_api_python(
        """
import os
from sqlalchemy import create_engine, text

name = os.environ["PHASE3_TEST_DATABASE_NAME"]
engine = create_engine(os.environ["PHASE3_TEST_ADMIN_URL"], isolation_level="AUTOCOMMIT")
try:
    with engine.connect() as connection:
        connection.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = :name AND pid <> pg_backend_pid()"
            ),
            {"name": name},
        )
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
finally:
    engine.dispose()
""",
        PHASE3_TEST_ADMIN_URL=admin_url,
        PHASE3_TEST_DATABASE_NAME=database_name,
    )


@dataclass
class TestApiServer:
    process: subprocess.Popen[bytes]
    url: str
    log_stream: Any
    data_dir: Path
    agent_token: str = field(repr=False)
    public_token: str = field(repr=False)
    tauri_token: str = field(repr=False)
    owned_processes: tuple[_OwnedProcess, ...] = ()
    _stopped: bool = False

    def stop(self) -> None:
        if self._stopped:
            return
        try:
            _stop_process_tree(
                self.process, port=urlsplit(self.url).port,
                owned_processes=self.owned_processes,
            )
        finally:
            self.log_stream.close()
        self._stopped = True


def _start_api_server(
    *,
    database_url: str,
    data_dir: Path,
    log_path: Path,
    agent_token: str,
    public_token: str,
    tauri_token: str,
    inject_apply_crash: bool = False,
) -> TestApiServer:
    port = _reserve_loopback_port()
    log_stream = log_path.open("wb")
    environment = {
        **os.environ,
        "DATABASE_URL": database_url,
        "API_SERVER_PUBLIC_TOKEN": public_token,
        "API_SERVER_TAURI_TOKEN": tauri_token,
        "API_SERVER_AGENT_TOKEN": agent_token,
        "API_SERVER_DATA_DIR": str(data_dir),
        "API_SERVER_ENVIRONMENT": "development",
        "API_SERVER_ALLOWED_ORIGINS": "http://localhost:3000",
        "API_SERVER_ALLOWED_HOSTS": "127.0.0.1,localhost,testserver",
        "PHASE3_API_PORT": str(port),
        "PHASE3_TEST_INJECT_APPLY_CRASH": "1" if inject_apply_crash else "0",
    }
    process = subprocess.Popen(
        [
            shutil.which("uv") or "uv",
            "run",
            "--project",
            str(API_ROOT),
            "python",
            "-c",
            _API_SERVER_BOOTSTRAP,
        ],
        cwd=API_ROOT,
        env=environment,
        stdin=subprocess.DEVNULL,
        stdout=log_stream,
        stderr=subprocess.STDOUT,
        creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0,
        start_new_session=os.name != "nt",
    )
    url = f"http://127.0.0.1:{port}"
    server = TestApiServer(
        process=process, url=url, log_stream=log_stream, data_dir=data_dir,
        agent_token=agent_token, public_token=public_token, tauri_token=tauri_token,
    )
    try:
        if os.name == "nt":
            server.owned_processes = _capture_windows_process_tree(process)
        deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
        while time.monotonic() < deadline:
            if process.poll() is not None:
                # Report exception classes only: never echo URLs, tokens or paths.
                classes = re.findall(
                    r"(?m)^([\w.]+(?:Error|Exception)):",
                    log_path.read_text(encoding="utf-8", errors="replace"),
                )
                raise RuntimeError(
                    "test-owned API Server exited before readiness; classes="
                    + ",".join(classes[-3:])
                )
            try:
                if httpx.get(f"{url}/ok", timeout=0.25).status_code == 200:
                    if os.name == "nt":
                        server.owned_processes = _extend_windows_process_tree(server.owned_processes)
                    return server
            except httpx.HTTPError:
                pass
            time.sleep(0.05)
        raise TimeoutError("test-owned API Server did not become ready")
    except BaseException:
        server.stop()
        raise


class FakeSandboxFiles:
    def __init__(
        self,
        *,
        fail_write_paths: frozenset[str] = frozenset(),
        truncate_read_paths: frozenset[str] = frozenset(),
    ) -> None:
        self._directories = {"/workspace"}
        self._contents: dict[str, bytes] = {}
        self._fail_write_paths = fail_write_paths
        self._truncate_read_paths = truncate_read_paths

    @staticmethod
    def _check(path: str, user: str | None = None) -> None:
        if user == "root" and path in {MANIFEST_HELPER_ROOT, MANIFEST_HELPER_PATH}:
            return
        if path != "/workspace" and not path.startswith("/workspace/"):
            raise PermissionError("only /workspace is available to the deterministic fake")

    async def exists(self, path: str, *, user: str | None = None) -> bool:
        self._check(path, user)
        return path in self._directories or path in self._contents

    async def remove(self, path: str, *, user: str | None = None) -> None:
        self._check(path, user)
        prefix = f"{path.rstrip('/')}/"
        self._contents = {
            candidate: content
            for candidate, content in self._contents.items()
            if candidate != path and not candidate.startswith(prefix)
        }
        self._directories = {
            candidate
            for candidate in self._directories
            if candidate != path and not candidate.startswith(prefix)
        }

    async def make_dir(self, path: str, *, user: str | None = None) -> None:
        self._check(path, user)
        self._directories.add(path)

    async def get_info(self, path: str) -> SimpleNamespace:
        self._check(path)
        if path in self._directories:
            return SimpleNamespace(type=FileType.DIR)
        if path in self._contents:
            return SimpleNamespace(type=FileType.FILE)
        raise FileNotFoundException(path)

    async def write(
        self, path: str, content: bytes, *, user: str | None = None
    ) -> None:
        self._check(path, user)
        if path == "/workspace":
            raise IsADirectoryError(path)
        if path in self._fail_write_paths:
            raise FileNotFoundException(path)
        self._contents[path] = bytes(content)

    async def read(self, path: str, *, format: str) -> bytes:
        self._check(path)
        if format != "bytes" or path not in self._contents:
            raise FileNotFoundException(path)
        content = self._contents[path]
        if path in self._truncate_read_paths:
            return content[:-1] if content else b"\0"
        return content

    def manifest(self) -> bytes:
        files = [
            {
                "relativePath": path.removeprefix("/workspace/"),
                "sizeBytes": len(content),
                "sha256": hashlib.sha256(content).hexdigest(),
            }
            for path, content in sorted(self._contents.items())
            if path.startswith("/workspace/")
        ]
        return json.dumps({"schemaVersion": 1, "files": files}, separators=(",", ":")).encode(
            "utf-8"
        )


class FakeSandboxCommands:
    async def list(self) -> list[object]:
        return []

    async def kill(self, _pid: int) -> None:
        return None

    def __init__(self, files: FakeSandboxFiles) -> None:
        self._files = files

    async def run(
        self,
        command: str,
        *,
        cwd: str = "/workspace",
        timeout: int = 1800,
        user: str | None = None,
    ) -> SimpleNamespace:
        if user == "root" and command in {
            WORKSPACE_OWNERSHIP_COMMAND,
            MANIFEST_HELPER_MODE_COMMAND,
        }:
            return SimpleNamespace(stdout="", stderr="", exit_code=0)
        if command != MANIFEST_HELPER_COMMAND or cwd != "/workspace" or timeout != 1800:
            return SimpleNamespace(stdout="", stderr="unsupported deterministic command", exit_code=1)
        return SimpleNamespace(stdout=self._files.manifest().decode("utf-8"), stderr="", exit_code=0)


class FakeE2BSandbox:
    """Small E2B-SDK boundary fake; the official AsyncE2BSandbox wraps it."""

    def __init__(
        self,
        sandbox_id: str,
        *,
        fail_write_paths: frozenset[str] = frozenset(),
        truncate_read_paths: frozenset[str] = frozenset(),
    ) -> None:
        self.sandbox_id = sandbox_id
        self.files = FakeSandboxFiles(
            fail_write_paths=fail_write_paths,
            truncate_read_paths=truncate_read_paths,
        )
        self.commands = FakeSandboxCommands(self.files)
        self.running = True
        self.kill_calls = 0

    async def is_running(self) -> bool:
        return self.running

    async def kill(self) -> None:
        self.kill_calls += 1
        self.running = False


class FakeE2BFactory:
    def __init__(
        self,
        *,
        owner_token: str = "unit",
        fail_write_paths: frozenset[str] = frozenset(),
        truncate_read_paths: frozenset[str] = frozenset(),
        fail_create: bool = False,
    ) -> None:
        self._owner_token = owner_token
        self._fail_write_paths = fail_write_paths
        self._truncate_read_paths = truncate_read_paths
        self._fail_create = fail_create
        self.create_calls: list[dict[str, object]] = []
        self.sandboxes: dict[str, FakeE2BSandbox] = {}

    async def create(self, **kwargs: object) -> FakeE2BSandbox:
        self.create_calls.append(dict(kwargs))
        if self._fail_create:
            raise RuntimeError("test-owned provider outage")
        sandbox_id = f"phase3-test-{self._owner_token}-generation-{uuid4().hex}"
        sandbox = FakeE2BSandbox(
            sandbox_id,
            fail_write_paths=self._fail_write_paths,
            truncate_read_paths=self._truncate_read_paths,
        )
        self.sandboxes[sandbox_id] = sandbox
        return sandbox

    async def connect(self, sandbox_id: str) -> FakeE2BSandbox:
        sandbox = self.sandboxes.get(sandbox_id)
        if sandbox is None:
            raise RuntimeError("test fake generation not found")
        return sandbox


@dataclass(frozen=True)
class ManagedWorkspace:
    workspace_id: UUID
    workspace_binding_version: int
    workspace_root: Path


@dataclass(frozen=True)
class OpenedWorkspaceSession:
    session: WorkspaceExecutionSession
    api: ApiServerWorkspaceClient
    lifecycle: WorkspaceSandboxLifecycle
    repository: SandboxStoreRepository
    store: InMemoryStore
    fake_e2b: FakeE2BFactory


@dataclass
class WorkspaceRuntimeStack:
    api: TestApiServer
    agent: TestAgentServer
    runtime_token: str
    test_root: Path
    owner_token: str

    @contextlib.contextmanager
    def restarted_agent(self):
        """Restart only the local Agent, retaining test-owned provider state."""
        self.agent.stop()
        with running_agent_server(
            self.test_root / "agent-application", workspace_root=AGENT_ROOT,
            config_name="workspace_execution.langgraph.json",
            extra_env={
                "API_SERVER_URL": self.api.url,
                "API_SERVER_AGENT_TOKEN": self.api.agent_token,
                "AGENT_SERVER_RUNTIME_TOKEN": self.runtime_token,
                "E2B_API_KEY": "test-only-e2b-credential",
                "PHASE3_TEST_OWNER": self.owner_token,
                "PHASE3_TEST_SANDBOX_ROOT": str(self.test_root / "sandbox-provider"),
            },
        ) as agent:
            self.agent = agent
            yield

    def create_workspace(self, *, name: str = "Workspace runtime integration") -> ManagedWorkspace:
        response = httpx.post(
            f"{self.api.url}/api/v1/workspaces",
            headers={"Authorization": f"Bearer {self.api.public_token}"},
            json={"kind": "managed", "name": name},
            timeout=5,
        )
        assert response.status_code == 201, response.text
        payload = response.json()
        workspace_id = UUID(payload["id"])
        binding_version = int(payload["primaryWorkspace"]["bindingVersion"])
        root = self.api.data_dir / "workspaces" / str(workspace_id) / "workspace"
        assert root.is_dir()
        return ManagedWorkspace(workspace_id, binding_version, root)

    def create_bound_thread(self, workspace: ManagedWorkspace) -> UUID:
        client = get_sync_client(
            url=self.agent.url,
            headers={"Authorization": f"Bearer {self.agent.ui_token}"},
        )
        thread_id = uuid4()
        thread = client.threads.create(
            thread_id=str(thread_id),
            graph_id="agent",
            metadata={
                "workspace_id": str(workspace.workspace_id),
                "workspace_binding_version": workspace.workspace_binding_version,
            },
        )
        assert UUID(str(thread["thread_id"])) == thread_id
        return thread_id

    def create_linked_workspace(self, *, name: str, workspace_root: Path) -> ManagedWorkspace:
        workspace_root.mkdir(parents=True, exist_ok=False)
        intent = httpx.post(
            f"{self.api.url}/api/internal/v1/workspace-folder-intents",
            headers={"Authorization": f"Bearer {self.api.tauri_token}"},
            json={"selectedPath": str(workspace_root)},
            timeout=5,
        )
        assert intent.status_code == 201, intent.text
        response = httpx.post(
            f"{self.api.url}/api/v1/workspaces",
            headers={"Authorization": f"Bearer {self.api.public_token}"},
            json={
                "kind": "linked",
                "name": name,
                "workspaceIntentId": intent.json()["id"],
            },
            timeout=5,
        )
        assert response.status_code == 201, response.text
        payload = response.json()
        return ManagedWorkspace(
            workspace_id=UUID(payload["id"]),
            workspace_binding_version=int(payload["primaryWorkspace"]["bindingVersion"]),
            workspace_root=workspace_root,
        )

    def relink_workspace(self, workspace: ManagedWorkspace, *, workspace_root: Path) -> ManagedWorkspace:
        workspace_root.mkdir(parents=True, exist_ok=False)
        intent = httpx.post(
            f"{self.api.url}/api/internal/v1/workspace-folder-intents",
            headers={"Authorization": f"Bearer {self.api.tauri_token}"},
            json={"selectedPath": str(workspace_root)},
            timeout=5,
        )
        assert intent.status_code == 201, intent.text
        response = httpx.post(
            f"{self.api.url}/api/v1/workspaces/{workspace.workspace_id}/relink",
            headers={"Authorization": f"Bearer {self.api.public_token}"},
            json={"workspaceIntentId": intent.json()["id"]},
            timeout=5,
        )
        assert response.status_code == 200, response.text
        payload = response.json()
        return ManagedWorkspace(
            workspace_id=workspace.workspace_id,
            workspace_binding_version=int(payload["primaryWorkspace"]["bindingVersion"]),
            workspace_root=workspace_root,
        )

    def environment(self) -> WorkspaceRuntimeEnvironment:
        return WorkspaceRuntimeEnvironment(
            api_server_url=self.api.url,
            api_server_agent_token=self.api.agent_token,
            agent_server_url=self.agent.url,
            agent_server_runtime_token=self.runtime_token,
            e2b_api_key="test-only-e2b-credential",
        )

    async def open_session(
        self,
        *,
        workspace: ManagedWorkspace,
        thread_id: UUID,
        fake_e2b: FakeE2BFactory,
        store: InMemoryStore,
    ) -> WorkspaceExecutionSession:
        opened = await self.open_session_resources(
            workspace=workspace,
            thread_id=thread_id,
            fake_e2b=fake_e2b,
            store=store,
        )
        return opened.session

    async def open_session_resources(
        self,
        *,
        workspace: ManagedWorkspace,
        thread_id: UUID,
        fake_e2b: FakeE2BFactory | None = None,
        store: InMemoryStore | None = None,
        run_id: UUID | None = None,
    ) -> OpenedWorkspaceSession:
        environment = self.environment()
        api = ApiServerWorkspaceClient(environment)
        resolved = await WorkspaceRuntimeResolver(
            AgentRuntimeThreadClient(environment), api
        ).resolve(thread_id)
        assert resolved.binding.workspace_id == workspace.workspace_id
        active_store = store or InMemoryStore()
        repository = SandboxStoreRepository(active_store)
        active_fake_e2b = fake_e2b or FakeE2BFactory(owner_token=self.owner_token)
        lifecycle = WorkspaceSandboxLifecycle(
            repository=repository,
            has_e2b_credential=True,
            create_sandbox=active_fake_e2b.create,
            connect_sandbox=active_fake_e2b.connect,
            template_identity=TemplateIdentity("test-workspace-v1", "3" * 64),
        )
        session = await WorkspaceExecutionSession.open(
            api=api,
            lifecycle=lifecycle,
            synchronizer=WorkspaceSynchronizer(api),
            workspace_id=workspace.workspace_id,
            thread_id=thread_id,
            run_id=run_id or uuid4(),
            workspace_binding_version=workspace.workspace_binding_version,
            network_mode="offline",
            permission_profile_revision=1,
        )
        return OpenedWorkspaceSession(
            session=session,
            api=api,
            lifecycle=lifecycle,
            repository=repository,
            store=active_store,
            fake_e2b=active_fake_e2b,
        )

    def readiness(
        self, workspace: ManagedWorkspace, thread_id: UUID | None = None
    ) -> dict[str, object]:
        params: dict[str, str | int] = {
            "bindingVersion": workspace.workspace_binding_version
        }
        if thread_id is not None:
            params["threadId"] = str(thread_id)
        response = httpx.get(
            f"{self.agent.url}/workspace-runtime/workspaces/{workspace.workspace_id}/readiness",
            params=params,
            headers={"Authorization": f"Bearer {self.agent.ui_token}"},
            timeout=5,
        )
        assert response.status_code == 200, response.text
        return cast(dict[str, object], response.json())


@contextlib.contextmanager
def running_workspace_runtime_stack(
    tmp_path: Path,
    *,
    inject_apply_crash: bool = False,
    e2b_credential: bool = True,
    approval: bool = False,
) -> Iterator[WorkspaceRuntimeStack]:
    admin_url = os.environ.get("API_SERVER_TEST_ADMIN_URL")
    if admin_url is None:
        pytest.skip("API_SERVER_TEST_ADMIN_URL is required for Phase 3 integration tests")
    database_name = f"api_server_test_{uuid4().hex}"
    database_url = _sibling_database_url(admin_url, database_name)
    owner_token = uuid4().hex
    system_temp_root = Path(tempfile.gettempdir()).resolve()
    owner_root = (system_temp_root / f"opendesign-phase3-{owner_token}").resolve()
    if owner_root.is_relative_to(AGENT_ROOT):
        raise ValueError("refusing to create a test root inside the repository")
    owner_root.mkdir(parents=True)
    marker = owner_root / ".phase3-workspace-runtime-owner"
    marker.write_text(owner_token, encoding="utf-8")
    api_data_dir = owner_root / "api-data"
    api_data_dir.mkdir()
    _create_database(admin_url, database_name)
    api: TestApiServer | None = None
    try:
        _migrate_database(database_url)
        api = _start_api_server(
            database_url=database_url,
            data_dir=api_data_dir,
            log_path=owner_root / "api-server.log",
            agent_token=secrets.token_urlsafe(32),
            public_token=secrets.token_hex(32),
            tauri_token=secrets.token_urlsafe(32),
            inject_apply_crash=inject_apply_crash,
        )
        application = owner_root / "agent-application"
        application.mkdir()
        for fixture_name in (
            "workspace_execution_agent.py",
            "workspace_execution_http_app.py",
            *(("phase6_approval_agent.py",) if approval else ()),
        ):
            shutil.copy2(
                AGENT_ROOT / "tests" / "fixtures" / fixture_name,
                application / fixture_name,
            )
        if not approval:
            fixture_support = application / "tests" / "fixtures"
            fixture_support.mkdir(parents=True)
            shutil.copy2(
                AGENT_ROOT / "tests" / "__init__.py",
                fixture_support.parent / "__init__.py",
            )
            shutil.copy2(
                AGENT_ROOT / "tests" / "fixtures" / "empty_plugin_runtime.py",
                fixture_support / "empty_plugin_runtime.py",
            )
        shutil.copytree(AGENT_ROOT / "src", application / "src")
        config = {
            "dependencies": ["."],
            "graphs": {"agent": (
                "./phase6_approval_agent.py:agent" if approval
                else "./workspace_execution_agent.py:agent"
            )},
            "env": {},
            "auth": {
                "path": "./src/interfaces/langgraph/auth.py:auth",
                "disable_studio_auth": True,
            },
            "http": {
                "app": "./src/interfaces/langgraph/app.py:app" if approval else "./workspace_execution_http_app.py:app",
                "middleware_order": "auth_first",
                "enable_custom_route_auth": True,
            },
        }
        (application / "workspace_execution.langgraph.json").write_text(
            json.dumps(config, indent=2), encoding="utf-8"
        )
        runtime_token = secrets.token_urlsafe(32)
        agent_environment = {
            "API_SERVER_URL": api.url,
            "API_SERVER_AGENT_TOKEN": api.agent_token,
            "AGENT_SERVER_RUNTIME_TOKEN": runtime_token,
            "E2B_API_KEY": "test-only-e2b-credential" if e2b_credential else "",
            "PHASE3_TEST_OWNER": owner_token,
            "PHASE3_TEST_SANDBOX_ROOT": str(owner_root / "sandbox-provider"),
        }
        with running_agent_server(
            application,
            workspace_root=AGENT_ROOT,
            config_name="workspace_execution.langgraph.json",
            extra_env=agent_environment,
        ) as agent:
            yield WorkspaceRuntimeStack(
                api=api,
                agent=agent,
                runtime_token=runtime_token,
                test_root=owner_root,
                owner_token=owner_token,
            )
    finally:
        if api is not None:
            api.stop()
        _drop_database(admin_url, database_name)
        if (
            owner_root.is_relative_to(system_temp_root)
            and marker.is_file()
            and marker.read_text(encoding="utf-8") == owner_token
        ):
            shutil.rmtree(owner_root)
