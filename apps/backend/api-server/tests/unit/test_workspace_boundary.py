from __future__ import annotations

import subprocess
import tomllib
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parents[2]
EXPECTED_RUNTIME = {
    "alembic": "1.19.2",
    "fastapi": "0.141.1",
    "fastcrud": "0.22.3",
    "psycopg": "3.3.5",
    "pydantic": "2.13.5",
    "pydantic-settings": "2.15.0",
    "sqlalchemy": "2.0.52",
    "uvicorn": "0.52.4",
}


def test_api_server_is_an_independent_python_workspace() -> None:
    pyproject_path = WORKSPACE_ROOT / "pyproject.toml"
    lock_path = WORKSPACE_ROOT / "uv.lock"
    env_example_path = WORKSPACE_ROOT / ".env.example"

    assert pyproject_path.is_file()
    assert lock_path.is_file()
    assert not (WORKSPACE_ROOT.parent / "pyproject.toml").exists()
    assert not (WORKSPACE_ROOT.parent / ".venv").exists()

    workspace = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    assert workspace["project"]["requires-python"] == ">=3.12,<3.13"
    assert workspace["tool"]["uv"]["package"] is False

    dependencies = {
        dependency.partition("==")[0]
        .replace("[asyncio]", "")
        .replace("[standard]", "")
        .replace("[binary]", ""): dependency.partition("==")[2]
        for dependency in workspace["project"]["dependencies"]
    }
    assert {name: dependencies[name] for name in EXPECTED_RUNTIME} == EXPECTED_RUNTIME
    assert "agent-server" not in workspace["project"]["dependencies"]
    assert "mcp-providers" not in workspace["project"]["dependencies"]
    assert "dlubal-rfem-mcp" not in workspace["project"]["dependencies"]

    env_values = dict(
        line.split("=", maxsplit=1)
        for line in env_example_path.read_text(encoding="utf-8").splitlines()
        if line and not line.startswith("#")
    )
    assert env_values["API_SERVER_PUBLIC_TOKEN"] == ""
    assert env_values["API_SERVER_TAURI_TOKEN"] == ""
    assert env_values["API_SERVER_AGENT_TOKEN"] == ""
    assert env_values["API_SERVER_DATA_DIR"] == ""

    tracked_env = subprocess.run(
        ["git", "ls-files", "--error-unmatch", ".env"],
        cwd=WORKSPACE_ROOT,
        check=False,
        capture_output=True,
        text=True,
    )
    assert tracked_env.returncode != 0
