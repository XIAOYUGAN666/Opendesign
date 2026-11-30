from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from src.agent.workspace.sandbox.owner_lock import (
    AgentSandboxOwnerLock,
    AgentSandboxOwnerLockError,
)

AGENT_SERVER_ROOT = Path(__file__).resolve().parents[2]
_PROBE = """
import sys
from pathlib import Path
from src.agent.workspace.sandbox.owner_lock import AgentSandboxOwnerLock, AgentSandboxOwnerLockError
try:
    lock = AgentSandboxOwnerLock.acquire(Path(sys.argv[1]))
except AgentSandboxOwnerLockError as error:
    print(error.category)
    raise SystemExit(2)
lock.release()
print('acquired')
"""
_HOLDER = """
import sys
import time
from pathlib import Path
from src.agent.workspace.sandbox.owner_lock import AgentSandboxOwnerLock
lock = AgentSandboxOwnerLock.acquire(Path(sys.argv[1]))
print('acquired', flush=True)
time.sleep(60)
"""


def _probe(state_dir: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", _PROBE, str(state_dir)],
        cwd=AGENT_SERVER_ROOT,
        capture_output=True,
        check=False,
        text=True,
        timeout=10,
    )


def test_owner_lock_rejects_another_process_and_os_releases_after_crash(
    tmp_path: Path,
) -> None:
    state_dir = tmp_path / "agent-state"
    owner = AgentSandboxOwnerLock.acquire(state_dir)
    try:
        contender = _probe(state_dir)
        assert contender.returncode == 2
        assert contender.stdout.strip() == "AGENT_SANDBOX_OWNER_ACTIVE"
    finally:
        owner.release()

    holder = subprocess.Popen(
        [sys.executable, "-c", _HOLDER, str(state_dir)],
        cwd=AGENT_SERVER_ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        assert holder.stdout is not None
        assert holder.stdout.readline().strip() == "acquired"
    finally:
        holder.kill()
        holder.wait(timeout=10)
        if holder.stdout is not None:
            holder.stdout.close()
        if holder.stderr is not None:
            holder.stderr.close()

    after_crash = _probe(state_dir)
    assert after_crash.returncode == 0, after_crash.stderr
    assert after_crash.stdout.strip() == "acquired"


def test_agent_control_app_holds_owner_lock_for_its_lifespan(
    tmp_path: Path,
    monkeypatch,
) -> None:
    from starlette.testclient import TestClient

    from src.interfaces.langgraph.app import app

    state_dir = tmp_path / "agent-state"
    monkeypatch.setenv("AGENT_SERVER_STATE_DIR", str(state_dir))
    monkeypatch.setenv("AGENT_SERVER_URL", "http://127.0.0.1:8123")
    monkeypatch.setenv("AGENT_SERVER_RUNTIME_TOKEN", "runtime-token-for-owner-test")
    with TestClient(app):
        assert (state_dir / "agent-runtime-owner.lock").is_file()
        try:
            second_owner = AgentSandboxOwnerLock.acquire(state_dir)
        except AgentSandboxOwnerLockError as error:
            assert error.category == "AGENT_SANDBOX_OWNER_ACTIVE"
        else:
            second_owner.release()
            raise AssertionError("second Agent owner unexpectedly acquired the lock")
    assert _probe(state_dir).returncode == 0
