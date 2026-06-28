import logging
from pathlib import Path

from deepagents import FilesystemPermission
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
import pytest
from langchain_core.tools import tool

from app.agent.mcp import MissingMcpServerConfigMiddleware
from app.agent.params import assemble_mainline_params
from app.settings import Settings


@tool
def read_status() -> str:
    """Read local test status."""
    return "ok"


SETTINGS = Settings(
    deepseek_api_key="deepseek",
    openai_api_key="openai",
    langsmith_api_key=None,
    langsmith_project="opendesign-mainline-local",
    langsmith_endpoint=None,
    langsmith_workspace_id=None,
    enabled_model_ids=("openai:gpt-5.4-mini-2026-03-17",),
    default_model_id="openai:gpt-5.4-mini-2026-03-17",
)


async def _assemble_params(monkeypatch: pytest.MonkeyPatch):
    async def fake_load_mcp_tools(_config):
        return [read_status]

    monkeypatch.setattr("app.agent.params.load_mcp_tools", fake_load_mcp_tools)

    return await assemble_mainline_params(
        settings=SETTINGS,
        mcp_server_config={"test": {"transport": "http", "url": "http://127.0.0.1:8765/mcp"}},
        logger=logging.getLogger("test"),
    )


@pytest.mark.asyncio
async def test_params_include_official_deep_agent_kwargs(monkeypatch: pytest.MonkeyPatch) -> None:
    params = await _assemble_params(monkeypatch)

    assert params["model"] is not None
    assert read_status in params["tools"]
    assert params["context_schema"].__name__ == "MainlineRuntimeContext"
    assert "response_format" in params
    assert "interrupt_on" in params
    missing_mcp_middleware = next(
        item
        for item in params["middleware"]
        if isinstance(item, MissingMcpServerConfigMiddleware)
    )
    assert missing_mcp_middleware.configured_servers == frozenset({"test"})
    assert "skills" in params
    assert "backend" in params


@pytest.mark.asyncio
async def test_params_mount_disk_skills_through_official_backend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    params = await _assemble_params(monkeypatch)

    assert params["skills"] == ["/skills/"]

    backend = params["backend"]
    assert isinstance(backend, CompositeBackend)
    assert isinstance(backend.default, StateBackend)
    assert set(backend.routes) == {"/skills/"}

    skills_backend = backend.routes["/skills/"]
    assert isinstance(skills_backend, FilesystemBackend)
    assert skills_backend.virtual_mode is True
    assert skills_backend.cwd.resolve() == (Path(__file__).resolve().parents[2] / "skills").resolve()


@pytest.mark.asyncio
async def test_params_keep_disk_skills_read_only(monkeypatch: pytest.MonkeyPatch) -> None:
    params = await _assemble_params(monkeypatch)

    permissions = params["permissions"]
    assert any(
        isinstance(permission, FilesystemPermission)
        and permission.operations == ["write"]
        and permission.paths == ["/skills/**"]
        and permission.mode == "deny"
        for permission in permissions
    )


def test_mainline_skills_directory_uses_skill_md_layout() -> None:
    agent_server_root = Path(__file__).resolve().parents[2]

    assert (agent_server_root / "skills" / "mainline" / "SKILL.md").is_file()
    assert not (agent_server_root / "app" / "agent" / "skills").exists()
