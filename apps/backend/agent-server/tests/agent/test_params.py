import inspect
import logging
import threading
from pathlib import Path

import app.agent.params.assembly as params_assembly
import pytest
from app.agent.params import assemble_agent_params
from app.agent.params.coverage import (
    ACTIVE_CREATE_DEEP_AGENT_PARAM_NAMES,
    CREATE_DEEP_AGENT_PARAM_NAMES,
    PARAMETER_COVERAGE,
    validate_assembled_params,
)
from app.agent.params.memory import DEFAULT_MEMORY_PATH
from app.agent.params.middleware import create_middleware_param
from app.agent.params.model import ModelEnvironment
from app.agent.params.tools import create_tools_param
from deepagents import FilesystemPermission
from deepagents.backends import CompositeBackend, FilesystemBackend, StateBackend
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ModelRetryMiddleware,
    ToolCallLimitMiddleware,
    ToolRetryMiddleware,
)
from langchain_core.tools import tool


@tool
def read_status() -> str:
    """Read local test status."""
    return "ok"


MODEL_ENV = ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek")


@pytest.fixture(autouse=True)
def _agent_test_credentials(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    monkeypatch.setenv("DEEPSEEK_SEARCH_API_KEY", "synthetic-search")


def _assemble_params(monkeypatch: pytest.MonkeyPatch):
    return assemble_agent_params(
        model_environment=MODEL_ENV,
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
    assert root_dirs == {
        "backend",
        "context_schema",
        "memory",
        "middleware",
        "model",
        "permissions",
        "skills",
        "subagents",
        "system_prompt",
        "tools",
    }


def test_coverage_matches_official_create_deep_agent_signature() -> None:
    import deepagents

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
    assert tuple(inspect.signature(deepagents.create_deep_agent).parameters) == (
        CREATE_DEEP_AGENT_PARAM_NAMES
    )

    for name, entry in PARAMETER_COVERAGE.items():
        assert entry.name == name
        assert entry.owner_module.startswith("app.agent.params.")
        assert entry.reason


def test_parameter_factories_are_synchronous() -> None:
    assert not inspect.iscoroutinefunction(create_tools_param)
    assert not inspect.iscoroutinefunction(assemble_agent_params)


def test_params_include_official_deep_agent_kwargs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    params = _assemble_params(monkeypatch)

    validate_assembled_params(params)
    assert set(params) == ACTIVE_CREATE_DEEP_AGENT_PARAM_NAMES
    assert params["model"] is not None
    tool_names = [tool.name for tool in params["tools"]]
    assert tool_names == ["web_search", "web_fetch", "read_tool_result"]
    assert "read_context_status" not in tool_names
    assert "search_workspace_knowledge" not in tool_names
    assert params["context_schema"].__name__ == "AgentRuntimeContext"
    assert "response_format" not in params
    assert "interrupt_on" not in params
    middleware_type_names = [type(item).__name__ for item in params["middleware"]]
    assert middleware_type_names == [
        "RefreshingSkillsMiddleware",
        "FilesystemMiddleware",
        "RunActivityMiddleware",
        "TodoListMiddleware",
        "runtime_tool_selector",
        "ToolRetryMiddleware",
        "FileChangeMiddleware",
        "ApprovalPolicyMiddleware",
        "dynamic_model_switcher",
        "ToolMediaMiddleware",
        "KnowledgeVisualDeliveryMiddleware",
        "ModelRetryMiddleware",
        "ModelCallLimitMiddleware",
        "current_user_time",
        "composer_references",
        "project_results",
        "KnowledgeSafeSummarization",
        "ContextUsageMiddleware",
    ]
    assert {tool.name for tool in params["middleware"][1].tools} == {
        "ls",
        "read_file",
        "write_file",
        "edit_file",
        "glob",
        "grep",
        "execute",
    }
    assert not any(
        isinstance(item, ToolCallLimitMiddleware) and item.tool_name == "task"
        for item in params["middleware"]
    )
    tool_retry = next(item for item in params["middleware"] if isinstance(item, ToolRetryMiddleware))
    assert isinstance(tool_retry, ToolRetryMiddleware)
    assert tool_retry.max_retries == 1
    assert tool_retry._tool_filter is not None
    assert tool_retry.on_failure == "continue"
    assert tool_retry.initial_delay == 0.5
    assert tool_retry.backoff_factor == 2.0
    assert tool_retry.max_delay == 4.0
    assert tool_retry.jitter is True

    model_retry = next(item for item in params["middleware"] if isinstance(item, ModelRetryMiddleware))
    assert isinstance(model_retry, ModelRetryMiddleware)
    assert model_retry.max_retries == 2
    assert model_retry.on_failure == "continue"
    assert model_retry.initial_delay == 1.0
    assert model_retry.backoff_factor == 2.0
    assert model_retry.max_delay == 10.0
    assert model_retry.jitter is True
    model_limit = next(item for item in params["middleware"] if isinstance(item, ModelCallLimitMiddleware))
    assert isinstance(model_limit, ModelCallLimitMiddleware)
    assert model_limit.run_limit == 24
    assert model_limit.exit_behavior == "end"
    assert "skills" in params
    assert params["memory"] == [DEFAULT_MEMORY_PATH]
    assert "store" not in params
    assert "state_schema" not in params
    assert "checkpointer" not in params
    assert "backend" in params


def test_params_keep_web_tools_when_search_is_unconfigured(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("DEEPSEEK_SEARCH_API_KEY", raising=False)

    params = _assemble_params(monkeypatch)

    assert {"web_search", "web_fetch"} <= {tool.name for tool in params["tools"]}


def test_empty_plugin_catalog_keeps_the_approval_gate() -> None:
    middleware = create_middleware_param(
        model_environment=MODEL_ENV,
        logger=logging.getLogger("test"),
    )
    names = [type(item).__name__ for item in middleware]
    assert "ApprovalPolicyMiddleware" in names


def test_backend_param_is_created_directly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    current_thread_id = threading.get_ident()
    backend = StateBackend()
    observed: dict[str, object] = {}

    def create_backend_param(*, skills_root=None, attachment_backend=None) -> object:
        observed["thread_id"] = threading.get_ident()
        return backend

    monkeypatch.setattr(params_assembly, "create_backend_param", create_backend_param)

    params = _assemble_params(monkeypatch)

    assert params["backend"] is backend
    assert observed["thread_id"] == current_thread_id


def test_memory_param_is_active_and_filesystem_backed() -> None:
    assert PARAMETER_COVERAGE["memory"].status == "active"
    assert PARAMETER_COVERAGE["memory"].passed is True
    assert PARAMETER_COVERAGE["response_format"].status == "omitted_default"
    assert PARAMETER_COVERAGE["response_format"].passed is False
    assert PARAMETER_COVERAGE["interrupt_on"].status == "omitted_default"
    assert PARAMETER_COVERAGE["interrupt_on"].passed is False
    assert PARAMETER_COVERAGE["store"].status == "runtime_owned"
    assert PARAMETER_COVERAGE["store"].passed is False


def test_skills_mount_uses_managed_snapshot_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    params = _assemble_params(monkeypatch)
    agent_server_root = Path(__file__).resolve().parents[2]

    assert params["skills"] == ["/skills/"]

    backend = params["backend"]
    assert isinstance(backend, CompositeBackend)
    assert isinstance(backend.default, StateBackend)
    assert set(backend.routes) == {
        "/skills/",
        "/memories/",
        "/large_tool_results/",
        "/conversation_history/",
    }

    skills_backend = backend.routes["/skills/"]
    assert isinstance(skills_backend, FilesystemBackend)
    assert skills_backend.virtual_mode is True
    assert skills_backend.cwd.resolve() != (agent_server_root / "skills").resolve()
    assert not (skills_backend.cwd / "example-skill" / "SKILL.md").exists()
    listing = backend.ls("/skills/")
    if listing.error is not None:
        assert listing.error == "Path '/': path_not_found"
    else:
        assert not listing.entries

    memory_backend = backend.routes["/memories/"]
    assert isinstance(memory_backend, FilesystemBackend)
    assert memory_backend.virtual_mode is True
    assert memory_backend.cwd.resolve() == (agent_server_root / "memories").resolve()
    assert (agent_server_root / "memories" / "AGENTS.md").is_file()


def test_params_keep_disk_skills_and_memory_read_only(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    params = _assemble_params(monkeypatch)

    permissions = params["permissions"]
    denied_write_paths = {
        path
        for permission in permissions
        if isinstance(permission, FilesystemPermission)
        and permission.operations == ["write"]
        and permission.mode == "deny"
        for path in permission.paths
    }
    assert {"/skills/**", "/memories/**"} <= denied_write_paths


def test_params_register_context_and_knowledge_researchers(monkeypatch) -> None:
    monkeypatch.setenv("DEEPSEEK_API_KEY", "deepseek-test")
    monkeypatch.setenv("OPENAI_API_KEY", "openai-test")
    params = _assemble_params(monkeypatch)
    assert [subagent["name"] for subagent in params["subagents"]] == [
        "general-purpose",
        "knowledge-researcher",
    ]
    workspace_params = assemble_agent_params(
        model_environment=MODEL_ENV,
        logger=logging.getLogger("test"),
        workspace_execution=True,
    )
    assert [subagent["name"] for subagent in workspace_params["subagents"]] == [
        "general-purpose",
        "knowledge-researcher",
    ]
