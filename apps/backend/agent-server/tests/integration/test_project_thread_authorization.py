from __future__ import annotations

import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import httpx
import pytest
from langgraph_sdk import get_sync_client

from tests.support.agent_server_process import (
    TestAgentServer,
    running_agent_server,
    stage_fixture_application,
)


AGENT_ROOT = Path(__file__).resolve().parents[2]
API_ROOT = AGENT_ROOT.parent / "api-server"
FIXTURE_ROOT = AGENT_ROOT / "tests" / "fixtures"
DB_NAME_PATTERN = re.compile(r"api_server_test_[0-9a-f]{32}")


def _loopback_port() -> int:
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
        raise ValueError("integration tests require a loopback maintenance PostgreSQL URL")
    return urlunsplit(
        (parsed.scheme, parsed.netloc, f"/{database_name}", parsed.query, parsed.fragment)
    )


def _run_api_python(code: str, **environment: str) -> str:
    child_environment = dict(os.environ)
    child_environment.update(environment)
    try:
        result = subprocess.run(
            [shutil.which("uv") or "uv", "run", "--project", str(API_ROOT), "python", "-c", code],
            cwd=API_ROOT,
            env=child_environment,
            check=True,
            capture_output=True,
            text=True,
        )
    except subprocess.CalledProcessError as error:
        raise RuntimeError("API database helper failed") from error
    return result.stdout.strip()


def _create_database(admin_url: str, database_name: str) -> None:
    _run_api_python(
        """
import os
from sqlalchemy import create_engine, text

name = os.environ["PHASE2_TEST_DATABASE_NAME"]
engine = create_engine(os.environ["PHASE2_TEST_ADMIN_URL"], isolation_level="AUTOCOMMIT")
try:
    with engine.connect() as connection:
        connection.execute(text(f'CREATE DATABASE "{name}"'))
finally:
    engine.dispose()
""",
        PHASE2_TEST_ADMIN_URL=admin_url,
        PHASE2_TEST_DATABASE_NAME=database_name,
    )


def _migrate_database(database_url: str) -> None:
    _run_api_python(
        """
import os
from alembic import command
from alembic.config import Config

config = Config("alembic.ini")
config.set_main_option("sqlalchemy.url", os.environ["PHASE2_TEST_DATABASE_URL"])
command.upgrade(config, "head")
""",
        PHASE2_TEST_DATABASE_URL=database_url,
    )


def _drop_database(admin_url: str, database_name: str) -> None:
    _run_api_python(
        """
import os
from sqlalchemy import create_engine, text

name = os.environ["PHASE2_TEST_DATABASE_NAME"]
engine = create_engine(os.environ["PHASE2_TEST_ADMIN_URL"], isolation_level="AUTOCOMMIT")
try:
    with engine.connect() as connection:
        connection.execute(
            text(
                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                "WHERE datname = :database_name AND pid <> pg_backend_pid()"
            ),
            {"database_name": name},
        )
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
finally:
    engine.dispose()
""",
        PHASE2_TEST_ADMIN_URL=admin_url,
        PHASE2_TEST_DATABASE_NAME=database_name,
    )


@dataclass
class Phase2ApiServer:
    __test__ = False

    process: subprocess.Popen[bytes]
    url: str
    log_stream: object
    data_dir: Path
    agent_token: str = field(repr=False)
    public_token: str = field(repr=False)
    tauri_token: str = field(repr=False)
    project_id: str
    binding_version: int
    _stopped: bool = False

    def stop(self) -> None:
        if self._stopped:
            return
        if os.name == "nt":
            subprocess.run(
                ["taskkill", "/PID", str(self.process.pid), "/T", "/F"],
                check=False,
                capture_output=True,
            )
        else:
            self.process.terminate()
        try:
            self.process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=10)
        close = getattr(self.log_stream, "close", None)
        if callable(close):
            close()
        self._stopped = True


def _start_api_server(
    database_url: str,
    data_dir: Path,
    log_path: Path,
    *,
    credentials: tuple[str, str, str],
) -> Phase2ApiServer:
    agent_token, public_token, tauri_token = credentials
    port = _loopback_port()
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
        "PHASE2_API_PORT": str(port),
    }
    process = subprocess.Popen(
        [
            shutil.which("uv") or "uv",
            "run",
            "--project",
            str(API_ROOT),
            "python",
            "-c",
            (
                "import asyncio, os, sys\n"
                "if sys.platform == 'win32':\n"
                "    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())\n"
                "import uvicorn\n"
                "config = uvicorn.Config('src.interfaces.main:app', host='127.0.0.1', "
                "port=int(os.environ['PHASE2_API_PORT']), log_level='warning')\n"
                "server = uvicorn.Server(config)\n"
                "with asyncio.Runner(loop_factory=asyncio.SelectorEventLoop) as runner:\n"
                "    runner.run(server.serve())\n"
            ),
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
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        if process.poll() is not None:
            log_stream.close()
            raise RuntimeError("API Server exited before readiness")
        try:
            response = httpx.get(f"{url}/ok", timeout=0.25)
            if response.status_code == 200:
                return Phase2ApiServer(
                    process=process,
                    url=url,
                    log_stream=log_stream,
                    data_dir=data_dir,
                    agent_token=agent_token,
                    public_token=public_token,
                    tauri_token=tauri_token,
                    project_id="",
                    binding_version=1,
                )
        except httpx.HTTPError:
            pass
        time.sleep(0.05)
    subprocess.run(
        ["taskkill", "/PID", str(process.pid), "/T", "/F"],
        check=False,
        capture_output=True,
    ) if os.name == "nt" else process.terminate()
    log_stream.close()
    raise TimeoutError("API Server did not become ready")


@pytest.fixture
def api_server(tmp_path: Path) -> Phase2ApiServer:
    admin_url = os.environ.get("API_SERVER_TEST_ADMIN_URL")
    if admin_url is None:
        pytest.skip("API_SERVER_TEST_ADMIN_URL is required for Agent authorization integration tests")

    database_name = f"api_server_test_{uuid4().hex}"
    database_url = _sibling_database_url(admin_url, database_name)
    _create_database(admin_url, database_name)
    _migrate_database(database_url)
    credentials = (
        secrets.token_urlsafe(32),
        secrets.token_urlsafe(32),
        secrets.token_urlsafe(32),
    )
    agent_token, public_token, _ = credentials
    data_dir = tmp_path / "api-data"
    server: Phase2ApiServer | None = None
    try:
        server = _start_api_server(
            database_url,
            data_dir,
            tmp_path / "api-server.log",
            credentials=credentials,
        )
        headers = {"Authorization": f"Bearer {agent_token}"}
        with httpx.Client(base_url=server.url) as client:
            response = client.put(
                "/api/internal/v1/projects/legacy-default",
                headers=headers,
                json={"displayName": "OpenDesign", "workspaceKind": "managed"},
            )
        assert response.status_code == 200, response.text
        server.project_id = response.json()["id"]
        server.binding_version = response.json()["primaryWorkspace"]["bindingVersion"]
        yield server
    finally:
        if server is not None:
            server.stop()
        _drop_database(admin_url, database_name)


@pytest.fixture
def auth_application(tmp_path: Path) -> Path:
    application = stage_fixture_application(
        tmp_path / "application",
        fixture_root=FIXTURE_ROOT,
        fixture_names=("deterministic_chat_agent.py",),
        config_name="phase2-auth.langgraph.json",
    )
    (application / "app" / "security").parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(AGENT_ROOT / "app", application / "app", dirs_exist_ok=True)
    config = {
        "dependencies": ["."],
        "graphs": {"agent": "./deterministic_chat_agent.py:agent"},
        "env": {},
        "auth": {
            "path": "./app/security/auth.py:auth",
            "disable_studio_auth": True,
        },
        "http": {
            "app": "./app/http_app.py:app",
            "cors": {
                "allow_origins": ["http://localhost:3000"],
                "allow_methods": ["*"],
                "allow_headers": ["*"],
                "allow_credentials": False,
                "expose_headers": [
                    "x-pagination-total",
                    "x-pagination-next",
                    "content-location",
                ],
            },
            "enable_custom_route_auth": True,
        },
    }
    (application / "phase2-auth.langgraph.json").write_text(
        json.dumps(config, indent=2),
        encoding="utf-8",
    )
    return application


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _project_create(api: Phase2ApiServer, name: str) -> dict[str, object]:
    with httpx.Client(base_url=api.url) as client:
        response = client.post(
            "/api/v1/projects",
            headers=_headers(api.public_token),
            json={"kind": "managed", "name": name},
        )
    assert response.status_code == 201, response.text
    return response.json()


def _start_auth_server(
    application: Path,
    api: Phase2ApiServer,
):
    context = running_agent_server(
        application,
        project_root=AGENT_ROOT,
        config_name="phase2-auth.langgraph.json",
        extra_env={
            "API_SERVER_URL": api.url,
            "API_SERVER_AGENT_TOKEN": api.agent_token,
        },
    )
    return context


def test_ui_threads_are_project_bound_and_runs_are_closed(
    api_server: Phase2ApiServer,
    auth_application: Path,
) -> None:
    system_project_id = api_server.project_id
    version = api_server.binding_version
    ordinary = _project_create(api_server, "另一个项目")
    ordinary_id = str(ordinary["id"])
    ordinary_version = int(ordinary["primaryWorkspace"]["bindingVersion"])
    unavailable = _project_create(api_server, "暂时不可用")
    unavailable_id = str(unavailable["id"])
    unavailable_version = int(unavailable["primaryWorkspace"]["bindingVersion"])
    unavailable_root = api_server.data_dir / "projects" / unavailable_id / "workspace"
    assert unavailable_root.is_dir()
    unavailable_root.rmdir()
    unavailable_root.parent.rmdir()

    with _start_auth_server(auth_application, api_server) as server:
        with httpx.Client(base_url=server.url) as http:
            assert http.post("/threads/search", json={}).status_code == 401
            assert http.post(
                "/threads/search",
                headers=_headers("wrong-token"),
                json={},
            ).status_code == 401
            assert http.post(
                "/threads",
                headers=_headers(server.migration_token),
                json={
                    "metadata": {
                        "graph_id": "agent",
                        "project_id": system_project_id,
                        "workspace_binding_version": version,
                    }
                },
            ).status_code == 403

            malformed = http.post(
                "/threads",
                headers=_headers(server.ui_token),
                json={
                    "metadata": {
                        "graph_id": "agent",
                        "project_id": system_project_id,
                        "workspace_binding_version": version,
                        "forged": True,
                    }
                },
            )
            assert malformed.status_code == 422
            assert malformed.json()["detail"] == "INVALID_THREAD_METADATA"

            forged = http.post(
                "/threads",
                headers=_headers(server.ui_token),
                json={
                    "metadata": {
                        "graph_id": "agent",
                        "project_id": str(uuid4()),
                        "workspace_binding_version": 1,
                    }
                },
            )
            assert forged.status_code == 404
            assert forged.json()["detail"] == "PROJECT_NOT_FOUND"

            stale = http.post(
                "/threads",
                headers=_headers(server.ui_token),
                json={
                    "metadata": {
                        "graph_id": "agent",
                        "project_id": ordinary_id,
                        "workspace_binding_version": ordinary_version + 1,
                    }
                },
            )
            assert stale.status_code == 409
            assert stale.json()["detail"] == "WORKSPACE_BINDING_CHANGED"

            unavailable_response = http.post(
                "/threads",
                headers=_headers(server.ui_token),
                json={
                    "metadata": {
                        "graph_id": "agent",
                        "project_id": unavailable_id,
                        "workspace_binding_version": unavailable_version,
                    }
                },
            )
            assert unavailable_response.status_code == 409
            assert unavailable_response.json()["detail"] == "PROJECT_UNAVAILABLE"

        ui = get_sync_client(url=server.url, headers=_headers(server.ui_token))
        thread = ui.threads.create(
            thread_id=str(uuid4()),
            graph_id="agent",
            metadata={
                "project_id": system_project_id,
                "workspace_binding_version": version,
                "archived": False,
            },
        )
        thread_id = thread["thread_id"]
        updated = ui.threads.update(thread_id, metadata={"title": "项目会话"})
        assert updated is not None
        assert updated["metadata"] == {
            "graph_id": "agent",
            "project_id": system_project_id,
            "workspace_binding_version": version,
            "archived": False,
            "title": "项目会话",
        }

        with httpx.Client(base_url=server.url) as http:
            reassignment = http.patch(
                f"/threads/{thread_id}",
                headers=_headers(server.ui_token),
                json={"metadata": {"project_id": ordinary_id}},
            )
            assert reassignment.status_code == 422
            assert reassignment.json()["detail"] == "INVALID_THREAD_METADATA"

            retry = http.post(
                "/threads",
                headers=_headers(server.ui_token),
                json={
                    "thread_id": thread_id,
                    "if_exists": "do_nothing",
                    "metadata": {
                        "graph_id": "agent",
                        "project_id": ordinary_id,
                        "workspace_binding_version": ordinary_version,
                    },
                },
            )
            assert retry.status_code == 409

            run = http.post(
                f"/threads/{thread_id}/runs/wait",
                headers=_headers(server.ui_token),
                json={"assistant_id": "agent", "input": {"messages": []}},
            )
            assert run.status_code == 503
            assert run.json()["detail"] == "E2B_UNAVAILABLE"

            store = http.get(
                "/store/items",
                headers=_headers(server.ui_token),
                params={
                    "namespace": "migrations.thread-project-bindings",
                    "key": "current",
                },
            )
            assert store.status_code == 403

            archived = httpx.Client(base_url=api_server.url)
            try:
                archive_response = archived.patch(
                    f"/api/v1/projects/{system_project_id}",
                    headers=_headers(api_server.public_token),
                    json={"archive": True},
                )
                assert archive_response.status_code == 200
            finally:
                archived.close()

            after_archive = http.post(
                "/threads",
                headers=_headers(server.ui_token),
                json={
                    "metadata": {
                        "graph_id": "agent",
                        "project_id": system_project_id,
                        "workspace_binding_version": version,
                    }
                },
            )
            assert after_archive.status_code == 409
            assert after_archive.json()["detail"] == "PROJECT_ARCHIVED"


def test_auth_filters_graphs_and_scopes_migration_store(
    api_server: Phase2ApiServer,
    auth_application: Path,
) -> None:
    seed_config = {
        "dependencies": ["."],
        "graphs": {
            "agent": "./deterministic_chat_agent.py:agent",
            "other": "./deterministic_chat_agent.py:agent",
        },
        "env": {},
    }
    (auth_application / "phase2-seed.langgraph.json").write_text(
        json.dumps(seed_config, indent=2),
        encoding="utf-8",
    )
    with running_agent_server(
        auth_application,
        project_root=AGENT_ROOT,
        config_name="phase2-seed.langgraph.json",
    ) as seed:
        seed_client = get_sync_client(url=seed.url)
        seed_client.threads.create(graph_id="other")

    with _start_auth_server(auth_application, api_server) as server:
        migration = get_sync_client(
            url=server.url,
            headers=_headers(server.migration_token),
        )
        ui = get_sync_client(url=server.url, headers=_headers(server.ui_token))
        assert all(
            thread["metadata"].get("graph_id") == "agent"
            for thread in ui.threads.search()
        )
        assert all(
            thread["metadata"].get("graph_id") == "agent"
            for thread in migration.threads.search()
        )

        migration.store.put_item(
            ("migrations", "thread-project-bindings"),
            "current",
            {"schemaVersion": 1, "status": "running"},
            headers=_headers(server.migration_token),
        )
        item = migration.store.get_item(
            ("migrations", "thread-project-bindings"),
            "current",
            headers=_headers(server.migration_token),
        )
        value = item["value"] if isinstance(item, dict) else item.value
        assert value["status"] == "running"
