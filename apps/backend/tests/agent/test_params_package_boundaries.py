import ast
from importlib import import_module, util
from pathlib import Path

from src.agent.graphs.backend import create_backend_param
from src.agent.runtime.context import AgentRuntimeContext, create_context_schema_param
from src.agent.graphs.memory import (
    DEFAULT_MEMORY_PATH,
    MEMORIES_MOUNT,
    create_memory_param,
)
from src.agent.middleware import create_middleware_param
from src.agent.models import MODEL_IDS, ModelEnvironment, create_model_param
from src.agent.graphs.permissions import create_permissions_param
from src.agent.graphs.skills import SKILLS_MOUNT, managed_empty_skills_dir, create_skills_param
from src.agent.subagents.registration import create_subagents_param
from src.agent.graphs.system_prompt import create_system_prompt_param
from src.agent.tools import create_tools_param


AGENT_DIR = Path(__file__).resolve().parents[2] / "src" / "agent"
GRAPHS_DIR = AGENT_DIR / "graphs"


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
        and (node.level > 0 or node.module.startswith("src.agent."))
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
    init_files = sorted(GRAPHS_DIR.rglob("__init__.py"))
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
    model_dir = AGENT_DIR / "models"
    for path in model_dir.rglob("*.py"):
        source = path.read_text(encoding="utf-8")
        assert "src.infrastructure.config.settings" not in source, f"{path} imports business settings"
    environment = ModelEnvironment(openai_api_key="openai", deepseek_api_key="deepseek")
    assert environment.openai_api_key == "openai"


def test_runtime_middleware_uses_one_owned_subpackage_facade() -> None:
    runtime = import_module("src.agent.middleware.runtime")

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
        assert util.find_spec(f"src.agent.middleware.{old_module}") is None


def test_graph_construction_has_one_parameter_assembly() -> None:
    assembly = import_module("src.agent.graphs.assembly")
    assert assembly.assemble_agent_params is import_module("src.agent.graphs").assemble_agent_params
    assert (GRAPHS_DIR / "coverage.py").is_file()
    assert util.find_spec("src.agent.params") is None
