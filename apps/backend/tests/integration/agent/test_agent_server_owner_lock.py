from __future__ import annotations

import json
import shutil
from pathlib import Path

from pytest import MonkeyPatch

from src.agent.workspace.sandbox.owner_lock import (
    AgentSandboxOwnerLock,
    AgentSandboxOwnerLockError,
)
from tests.support.agent_server_process import (
    running_agent_server,
    stage_fixture_application,
)

AGENT_SERVER_ROOT = Path(__file__).resolve().parents[3]
FIXTURE_ROOT = AGENT_SERVER_ROOT / "tests" / "fixtures"


def test_langgraph_runtime_lifespan_owns_its_persistent_state_directory(
    tmp_path: Path, monkeypatch: MonkeyPatch,
) -> None:
    monkeypatch.delenv("AGENT_COLLABORATION_V2", raising=False)
    application = tmp_path / "application"
    stage_fixture_application(
        application,
        fixture_root=FIXTURE_ROOT,
        fixture_names=("deterministic_chat_agent.py",),
        config_name="agent-runtime-owner.langgraph.json",
    )
    shutil.copytree(AGENT_SERVER_ROOT / "src", application / "src")
    (application / "agent-runtime-owner.langgraph.json").write_text(
        json.dumps(
            {
                "dependencies": ["."],
                "graphs": {"agent": "./deterministic_chat_agent.py:agent"},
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
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    state_dir = application / ".langgraph_api"

    with running_agent_server(
        application,
        workspace_root=AGENT_SERVER_ROOT,
        config_name="agent-runtime-owner.langgraph.json",
        extra_env={
            "AGENT_SERVER_STATE_DIR": str(state_dir),
            "AGENT_SERVER_RUNTIME_TOKEN": "runtime-token-for-server-owner-test",
        },
    ):
        assert (state_dir / "agent-runtime-owner.lock").is_file()
        assert (state_dir / "collaboration.sqlite3").is_file()
        try:
            second_owner = AgentSandboxOwnerLock.acquire(state_dir)
        except AgentSandboxOwnerLockError as error:
            assert error.category == "AGENT_SANDBOX_OWNER_ACTIVE"
        else:
            second_owner.release()
            raise AssertionError("a second LangGraph runtime acquired the Store owner lock")

    after_shutdown = AgentSandboxOwnerLock.acquire(state_dir)
    after_shutdown.release()
