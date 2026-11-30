"""Real API subprocess fixture; credentials and PostgreSQL stay in this process.

Start with API's own interpreter and UUID/strict interrupt arguments. Read the
private ready JSON, then send {"command":"shutdown"} on stdin for teardown.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import re
import secrets
import signal
import socket
import sys
import tempfile
import threading
import time
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

import httpx
import uvicorn
from alembic import command
from alembic.config import Config
from dotenv import dotenv_values
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from src.interfaces.api.app_factory import create_app
from src.interfaces.api.lifespan import uvicorn_selector_event_loop_factory
from src.infrastructure.config.settings import Settings
from tests.support.postgres import SecretDatabaseUrl, build_ephemeral_database_url

API_ROOT = Path(__file__).resolve().parents[2]


def _maintenance_url() -> str:
    configured = os.environ.get("API_SERVER_TEST_ADMIN_URL")
    source = configured or dotenv_values(API_ROOT / ".env").get("DATABASE_URL")
    if not source:
        raise ValueError("local PostgreSQL test configuration is required")
    parsed = make_url(source)
    if parsed.get_backend_name() != "postgresql" or parsed.host not in {
        "localhost",
        "127.0.0.1",
        "::1",
    }:
        raise ValueError("fixture requires local PostgreSQL")
    if configured and parsed.database not in {"postgres", "template1"}:
        raise ValueError("test admin must name a maintenance database")
    return parsed.set(drivername="postgresql+psycopg", database="postgres").render_as_string(
        hide_password=False
    )


def _response_json(response: httpx.Response, expected_status: int) -> dict:
    if response.status_code != expected_status:
        raise RuntimeError("fixture production HTTP setup failed")
    return response.json()


def _prepare_draft(
    api_url: str,
    settings: Settings,
    data_root: Path,
    thread_id: UUID,
    logical_run_id: UUID,
    interrupt_id: str,
) -> dict:
    public = {"authorization": f"Bearer {settings.api_server_public_token.get_secret_value()}"}
    agent = {"authorization": f"Bearer {settings.api_server_agent_token.get_secret_value()}"}
    with httpx.Client(base_url=api_url, timeout=15) as client:
        workspace = _response_json(
            client.post(
                "/api/v1/workspaces",
                headers=public,
                json={"kind": "managed", "name": "Isolated task-end fixture"},
            ),
            201,
        )
        workspace_id = workspace["id"]
        binding_version = workspace["primaryWorkspace"]["bindingVersion"]
        # This is the fixture's own newly created synthetic engineering input.
        root = data_root / "workspaces" / workspace_id / "workspace"
        (root / "applied.txt").write_bytes(b"retained synthetic engineering input")
        binding = {"threadId": str(thread_id), "workspaceBindingVersion": binding_version}
        task = _response_json(
            client.post(
                f"/api/internal/v1/workspaces/{workspace_id}/workspace-tasks",
                headers=agent,
                json=binding,
            ),
            201,
        )
        lease = _response_json(
            client.post(
                f"/api/internal/v1/workspaces/{workspace_id}/workspace-run-leases",
                headers=agent,
                json={**binding, "runId": str(logical_run_id)},
            ),
            201,
        )
        task_url = f"/api/internal/v1/workspace-tasks/{task['taskId']}"
        _response_json(
            client.post(task_url + "/refresh", headers=agent, json={"leaseId": lease["leaseId"]}),
            200,
        )
        content = b"unapplied synthetic draft"
        staged = _response_json(
            client.post(
                task_url + "/overlay-stages",
                headers=agent,
                json={
                    "leaseId": lease["leaseId"],
                    "expectedOverlayVersion": 0,
                    "logicalRunId": str(logical_run_id),
                    "interruptId": interrupt_id,
                    "operations": [
                        {
                            "clientOperationId": str(uuid4()),
                            "kind": "add",
                            "relativePath": "draft.txt",
                            "resultSha256": sha256(content).hexdigest(),
                            "sizeBytes": len(content),
                        }
                    ],
                },
            ),
            201,
        )
        stage_url = task_url + "/overlay-stages/" + staged["stageId"]
        _response_json(
            client.put(
                stage_url + "/contents/" + staged["operations"][0]["operationId"],
                headers=agent,
                content=content,
            ),
            200,
        )
        _response_json(client.post(stage_url + "/seal", headers=agent), 200)
        _response_json(
            client.post(
                f"/api/internal/v1/workspace-run-leases/{lease['leaseId']}/interrupt",
                headers=agent,
            ),
            200,
        )
        draft = _response_json(
            client.get(
                task_url + f"/drafts/{logical_run_id}/{interrupt_id}",
                headers=agent,
            ),
            200,
        )
        return {
            "apiUrl": api_url,
            "agentToken": settings.api_server_agent_token.get_secret_value(),
            "workspaceId": workspace_id,
            "workspaceBindingVersion": binding_version,
            "draftReference": {key: value for key, value in draft.items() if key != "state"},
        }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ready-file", required=True, type=Path)
    parser.add_argument("--thread-id", required=True, type=UUID)
    parser.add_argument("--logical-run-id", required=True, type=UUID)
    parser.add_argument("--interrupt-id", required=True)
    args = parser.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9._:-]{1,128}", args.interrupt_id):
        parser.error("invalid interrupt ID")
    ready_file: Path = args.ready_file
    if ready_file.exists() or not ready_file.parent.is_dir():
        parser.error("ready file must be a new file in a private existing directory")
    logging.disable(logging.CRITICAL)
    admin_url = _maintenance_url()
    database_name = f"api_server_test_{uuid4().hex}"
    database_url = SecretDatabaseUrl(build_ephemeral_database_url(admin_url, database_name))
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    created = False
    server: uvicorn.Server | None = None
    server_thread: threading.Thread | None = None
    stop = threading.Event()
    ready_owned = False
    try:
        with admin_engine.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{database_name}"'))
        created = True
        config = Config(str(API_ROOT / "alembic.ini"))
        config.set_main_option("sqlalchemy.url", database_url)
        command.upgrade(config, "head")
        with tempfile.TemporaryDirectory(prefix="api_task_end_") as directory:
            data_root = Path(directory)
            settings = Settings(
                _env_file=None,
                database_url=database_url,
                api_server_public_token=secrets.token_urlsafe(32),
                api_server_tauri_token=secrets.token_urlsafe(32),
                api_server_agent_token=secrets.token_urlsafe(32),
                api_server_data_dir=str(data_root),
                api_server_allowed_origins="http://localhost:3000",
                mineru_token=None,
                dashscope_api_key=None,
                qdrant_api_key=None,
            )
            app = create_app(settings)
            logging.disable(logging.CRITICAL)
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
                listener.bind(("127.0.0.1", 0))
                listener.listen(128)
                port = listener.getsockname()[1]
                server = uvicorn.Server(
                    uvicorn.Config(
                        app,
                        loop=uvicorn_selector_event_loop_factory,
                        log_config=None,
                        log_level="critical",
                        access_log=False,
                    )
                )
                server_thread = threading.Thread(target=server.run, kwargs={"sockets": [listener]})
                server_thread.start()
                try:
                    deadline = time.monotonic() + 30
                    while not server.started:
                        if not server_thread.is_alive() or time.monotonic() >= deadline:
                            raise RuntimeError("fixture API startup failed")
                        time.sleep(0.02)
                    ready = _prepare_draft(
                        f"http://127.0.0.1:{port}",
                        settings,
                        data_root,
                        args.thread_id,
                        args.logical_run_id,
                        args.interrupt_id,
                    )
                    # Tokens go only into the caller's private file, never stdout or arguments.
                    with ready_file.open("x", encoding="utf-8") as output:
                        ready_owned = True
                        json.dump(ready, output)

                    def read_shutdown() -> None:
                        for line in sys.stdin:
                            try:
                                request = json.loads(line)
                            except ValueError:
                                continue
                            if request == {"command": "shutdown"}:
                                break
                        stop.set()

                    threading.Thread(target=read_shutdown, daemon=True).start()
                    signal.signal(signal.SIGTERM, lambda *_args: stop.set())
                    while server_thread.is_alive() and not stop.wait(0.1):
                        pass
                finally:
                    server.should_exit = True
                    server_thread.join(timeout=20)
                    if server_thread.is_alive():
                        raise RuntimeError("fixture API shutdown failed")
    finally:
        try:
            if ready_owned:
                ready_file.unlink(missing_ok=True)
        finally:
            try:
                if created:
                    with admin_engine.connect() as connection:
                        connection.execute(
                            text(
                                "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                                "WHERE datname = :name AND pid <> pg_backend_pid()"
                            ),
                            {"name": database_name},
                        )
                        connection.execute(text(f'DROP DATABASE IF EXISTS "{database_name}"'))
            finally:
                admin_engine.dispose()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:  # noqa: BLE001 - CLI errors must never render credential-bearing tracebacks.
        print(
            f"Task-end API fixture failed: {type(error).__name__}; details suppressed",
            file=sys.stderr,
        )
        raise SystemExit(2) from None
