"""Disposable HTTP stack for deterministic Workspace-runtime integration tests.

The helper deliberately starts the API as a separate child process.  Agent
tests only use its public HTTP contracts; they never import API application
code or point at an operator database.
"""

from __future__ import annotations

import contextlib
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
from typing import Any
from urllib.parse import urlsplit, urlunsplit
from uuid import UUID, uuid4

import httpx
import pytest
from langgraph_sdk import get_sync_client

from tests.support.agent_server_process import (
    TestAgentServer,
    _capture_windows_process_tree,
    _extend_windows_process_tree,
    _OwnedProcess,
    _stop_process_tree,
    running_agent_server,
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
from src.infrastructure.config.settings import Settings
from src.interfaces.api.app_factory import create_app

app = create_app(Settings(_env_file=None))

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
        raise ValueError("current HTTP integration tests require loopback maintenance PostgreSQL")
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


@dataclass(frozen=True)
class ManagedWorkspace:
    workspace_id: UUID
    workspace_binding_version: int
    workspace_root: Path


@dataclass
class WorkspaceRuntimeStack:
    api: TestApiServer
    agent: TestAgentServer
    runtime_token: str
    test_root: Path
    owner_token: str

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



@contextlib.contextmanager
def running_workspace_runtime_stack(
    tmp_path: Path,
) -> Iterator[WorkspaceRuntimeStack]:
    admin_url = os.environ.get("API_SERVER_TEST_ADMIN_URL")
    if admin_url is None:
        pytest.skip("API_SERVER_TEST_ADMIN_URL is required for current HTTP integration tests")
    database_name = f"api_server_test_{uuid4().hex}"
    database_url = _sibling_database_url(admin_url, database_name)
    owner_token = uuid4().hex
    system_temp_root = Path(tempfile.gettempdir()).resolve()
    owner_root = (system_temp_root / f"opendesign-http-stack-{owner_token}").resolve()
    if owner_root.is_relative_to(AGENT_ROOT):
        raise ValueError("refusing to create a test root inside the repository")
    owner_root.mkdir(parents=True)
    marker = owner_root / ".workspace-runtime-test-owner"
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
        )
        application = owner_root / "agent-application"
        application.mkdir()
        shutil.copy2(
            AGENT_ROOT / "tests" / "fixtures" / "web_tools_agent.py",
            application / "web_tools_agent.py",
        )
        shutil.copytree(AGENT_ROOT / "src", application / "src")
        config = {
            "dependencies": ["."],
            "graphs": {"agent": "./web_tools_agent.py:agent"},
            "env": {},
            "auth": {
                "path": "./src/interfaces/langgraph/auth.py:auth",
                "disable_studio_auth": True,
            },
            "http": {
                "app": "./src/interfaces/langgraph/app.py:app",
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

            "PHASE3_TEST_OWNER": owner_token,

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
