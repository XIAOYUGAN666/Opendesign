import ast
from pathlib import Path

from app.agent.params.backend import create_backend_param
from app.agent.params.context_schema import AgentRuntimeContext
from app.agent.params.interrupt_on import create_interrupt_on
from app.agent.params.memory import (
    DEFAULT_MEMORY_PATH,
    MEMORIES_MOUNT,
    MEMORY_STORE_NAMESPACE,
    create_memory_param,
)
from app.agent.params.middleware import create_middleware_param
from app.agent.params.model import MODEL_IDS, ModelEnvironment, create_model_param
from app.agent.params.permissions import create_permissions_param
from app.agent.params.response_format import AgentArtifact
from app.agent.params.skills import SKILLS_DIR, SKILLS_MOUNT, create_skills_param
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
    assert callable(create_interrupt_on)
    assert MEMORIES_MOUNT == "/memories/"
    assert DEFAULT_MEMORY_PATH == "/memories/AGENTS.md"
    assert MEMORY_STORE_NAMESPACE == ("opendesign", "personal", "memories")
    assert create_memory_param() == [DEFAULT_MEMORY_PATH]
    assert callable(create_middleware_param)
    assert MODEL_IDS[0] == "openai:gpt-5.4-2026-03-05"
    assert callable(create_model_param)
    assert callable(create_permissions_param)
    assert AgentArtifact.__name__ == "AgentArtifact"
    assert SKILLS_MOUNT == "/skills/"
    assert SKILLS_DIR.name == "skills"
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
