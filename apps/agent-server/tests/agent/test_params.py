import logging
from pathlib import Path

from deepagents import FilesystemPermission
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
import pytest
from langchain_core.tools import tool

from app.agent.params import assemble_agent_params
from app.agent.params.coverage import (
    ACTIVE_CREATE_DEEP_AGENT_PARAM_NAMES,
    CREATE_DEEP_AGENT_PARAM_NAMES,
    PARAMETER_COVERAGE,
    validate_assembled_params,
)
from app.agent.params.middleware.missing_mcp_config import MissingMcpServerConfigMiddleware
from app.agent.params.model import ModelEnvironment


@tool
def read_status() -> str:
    """Read local test status."""
    return "ok"


MODEL_ENV = ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek")


async def _assemble_params(monkeypatch: pytest.MonkeyPatch):
    async def fake_load_mcp_tools(_config):
        return [read_status]

    monkeypatch.setattr("app.agent.params.tools.factory.load_mcp_tools", fake_load_mcp_tools)

    return await assemble_agent_params(
        model_environment=MODEL_ENV,
        mcp_server_config={"test": {"transport": "http", "url": "http://127.0.0.1:8765/mcp"}},
        logger=logging.getLogger("test"),
    )


def test_params_is_create_deep_agent_parameter_adapter_package() -> None:
    import app.agent.params as params_package

    assert Path(params_package.__file__).name == "__init__.py"
    assert hasattr(params_package, "__path__")


def test_params_root_only_contains_official_parameter_directories() -> None:
    params_dir = Path(__file__).resolve().parents[2] / "app" / "agent" / "params"
    root_files = {
        path.name
        for path in params_dir.iterdir()
        if path.is_file() and path.suffix == ".py"
    }
    root_dirs = {
        path.name
        for path in params_dir.iterdir()
        if path.is_dir() and path.name != "__pycache__"
    }

    assert root_files == {"__init__.py", "assembly.py", "coverage.py"}
    assert root_dirs == set(CREATE_DEEP_AGENT_PARAM_NAMES)


def test_coverage_matches_official_create_deep_agent_signature() -> None:
    assert CREATE_DEEP_AGENT_PARAM_NAMES == (
        "model",
        "tools",
        "system_prompt",
        "middleware",
        "subagents",
        "skills",
        "memory",
        "permissions",
        "backend",
        "interrupt_on",
        "response_format",
        "state_schema",
        "context_schema",
        "checkpointer",
        "store",
        "debug",
        "name",
        "cache",
    )
    assert tuple(PARAMETER_COVERAGE) == CREATE_DEEP_AGENT_PARAM_NAMES

    for name, entry in PARAMETER_COVERAGE.items():
        assert entry.name == name
        assert entry.owner_module.startswith("app.agent.params.")
        assert entry.reason


@pytest.mark.asyncio
async def test_params_include_official_deep_agent_kwargs(monkeypatch: pytest.MonkeyPatch) -> None:
    params = await _assemble_params(monkeypatch)

    validate_assembled_params(params)
    assert set(params) == ACTIVE_CREATE_DEEP_AGENT_PARAM_NAMES
    assert params["model"] is not None
    tool_names = [tool.name for tool in params["tools"]]
    assert tool_names == ["web_search", "read_status"]
    assert "read_context_status" not in tool_names
    assert "search_project_knowledge" not in tool_names
    assert read_status in params["tools"]
    assert params["context_schema"].__name__ == "AgentRuntimeContext"
    assert "response_format" in params
    assert "interrupt_on" in params
    missing_mcp_middleware = next(
        item
        for item in params["middleware"]
        if isinstance(item, MissingMcpServerConfigMiddleware)
    )
    assert missing_mcp_middleware.configured_servers == frozenset({"test"})
    middleware_type_names = [type(item).__name__ for item in params["middleware"]]
    assert middleware_type_names == [
        "MissingMcpServerConfigMiddleware",
        "runtime_tool_selector",
        "dynamic_model_switcher",
    ]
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


def test_agent_skills_directory_uses_skill_md_layout() -> None:
    agent_server_root = Path(__file__).resolve().parents[2]

    assert (agent_server_root / "skills" / "agent" / "SKILL.md").is_file()
    assert not (agent_server_root / "skills" / ("main" + "line")).exists()
    assert not (agent_server_root / "app" / "agent" / "skills").exists()
