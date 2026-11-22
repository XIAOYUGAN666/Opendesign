import ast
from importlib import import_module, util
from pathlib import Path

from app.agent.params.backend import create_backend_param
from app.agent.params.context_schema import AgentRuntimeContext, create_context_schema_param
from app.agent.params.memory import (
    DEFAULT_MEMORY_PATH,
    MEMORIES_MOUNT,
    create_memory_param,
)
from app.agent.params.middleware import create_middleware_param
from app.agent.params.model import MODEL_IDS, ModelEnvironment, create_model_param
from app.agent.params.permissions import create_permissions_param
from app.agent.params.skills import SKILLS_MOUNT, managed_empty_skills_dir, create_skills_param
from app.agent.params.subagents import create_subagents_param
from app.agent.params.system_prompt import create_system_prompt_param
from app.agent.params.tools import create_tools_param


PARAMS_DIR = Path(__file__).resolve().parents[2] / "app" / "agent" / "params"


def _is_docstring(node: ast.AST, index: int) -> bool:
    return (
        index == 0
        and isinstance(node, ast.Expr)
        and isinstance(node.value, ast.Constant)
        and isinstance(node.value.value, str)
    )


def _is_future_annotations(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.ImportFrom)
        and node.module == "__future__"
        and {alias.name for alias in node.names} == {"annotations"}
    )


def _is_facade_import(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.ImportFrom)
        and node.module is not None
        and node.module.startswith("app.agent.params.")
        and all(alias.name != "*" for alias in node.names)
    )


def _is_all_assignment(node: ast.AST) -> bool:
    if not isinstance(node, ast.Assign):
        return False
    if len(node.targets) != 1:
        return False
    target = node.targets[0]
    if not isinstance(target, ast.Name) or target.id != "__all__":
        return False
    if not isinstance(node.value, (ast.List, ast.Tuple)):
        return False
    return all(isinstance(item, ast.Constant) and isinstance(item.value, str) for item in node.value.elts)


def test_params_init_files_are_facades_only() -> None:
    init_files = sorted(PARAMS_DIR.rglob("__init__.py"))
    assert init_files

    for path in init_files:
        module = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for index, node in enumerate(module.body):
            assert (
                _is_docstring(node, index)
                or _is_future_annotations(node)
                or _is_facade_import(node)
                or _is_all_assignment(node)
            ), f"{path} contains non-facade statement: {type(node).__name__}"


def test_params_public_facades_remain_importable() -> None:
    assert callable(create_backend_param)
    assert AgentRuntimeContext.__name__ == "AgentRuntimeContext"
    assert callable(create_context_schema_param)
    assert MEMORIES_MOUNT == "/memories/"
    assert DEFAULT_MEMORY_PATH == "/memories/AGENTS.md"
    assert create_memory_param() == [DEFAULT_MEMORY_PATH]
    assert callable(create_middleware_param)
    assert MODEL_IDS[0] == "deepseek:deepseek-flash"
    assert callable(create_model_param)
    assert callable(create_permissions_param)
    assert SKILLS_MOUNT == "/skills/"
    assert managed_empty_skills_dir().name == "empty"
    assert callable(create_skills_param)
    assert callable(create_subagents_param)
    assert callable(create_system_prompt_param)
    assert callable(create_tools_param)


def test_model_package_does_not_import_app_settings() -> None:
    model_dir = PARAMS_DIR / "model"
    for path in model_dir.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "app.settings" not in source, f"{path} imports app.settings"
    environment = ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek")
    assert environment.openai_api_key == "openai"


def test_runtime_middleware_uses_one_owned_subpackage_facade() -> None:
    runtime = import_module("app.agent.params.middleware.runtime")

    assert callable(runtime.coerce_runtime_context)
    assert callable(runtime.create_runtime_model_middleware)
    assert callable(runtime.create_runtime_tool_selection_middleware)
    assert set(runtime.__all__) == {
        "OPTIONAL_NATIVE_TOOL_NAMES", "WEB_SEARCH_TOOL_NAME", "coerce_runtime_context",
        "create_runtime_model_middleware", "create_runtime_tool_selection_middleware",
        "select_runtime_tools",
    }

    for old_module in (
        "runtime_context",
        "runtime_mcp",
        "runtime_mcp_config",
        "runtime_model",
        "runtime_tools",
    ):
        assert util.find_spec(f"app.agent.params.middleware.{old_module}") is None


def test_active_parameter_packages_have_one_factory_and_bounded_depth() -> None:
    active_parameter_names = {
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

    for parameter_name in active_parameter_names:
        assert (PARAMS_DIR / parameter_name / "factory.py").is_file()

    for path in PARAMS_DIR.rglob("*.py"):
        parts = path.relative_to(PARAMS_DIR).parts
        # The knowledge query implementation has its own package shared by the
        # delegate and the diagnostics route. Keep other parameters flat.
        allowed_depth = (
            4 if parts[:2] == ("subagents", "knowledge_researcher") and parts[2] in {"retrieval", "tools"} else 3
        )
        assert len(parts) <= allowed_depth, path
