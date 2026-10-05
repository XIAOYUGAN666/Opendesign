from pathlib import Path


REMOVED_PATHS = (
    "app/agent/governance",
    "app/agent/" + "main" + "line",
    "app/agent/workflows",
    "app/agent/deep_agent",
    "app/agent/middleware",
    "app/agent/capabilities",
    "app/agent/policy",
    "app/agent/tools",
    "app/agent/mcp.py",
    "app/agent/models.py",
    "app/agent/params.py",
    "app/agent/permissions.py",
    "app/agent/schemas.py",
    "app/agent/subagents.py",
    "app/agent/tools.py",
    "app/agent/model_routing.py",
    "app/agent/tool_loader.py",
    "app/agent/tool_observability.py",
    "app/agent/skill_loader.py",
    "app/agent/prompts/system.md",
    "app/agent/skills/dlubal_rfem/SKILL.md",
    "app/mcp",
    "app/capability_runtime",
    "app/tool_runtime",
)


FORBIDDEN_TEXT_PARTS = (
    ("create_governance", "_graph"),
    ("select_workflow", "_profile"),
    ("software", "_read"),
    ("software", "_write"),
    ("software", "_execute"),
    ("software", "_export"),
    ("workspace", "_file"),
    ("create_governed", "_deep_agent"),
    ("route_dynamic", "_model"),
    ("OPENDESIGN_CAPABILITY", "_REGISTRY_PATH"),
    ("OPENDESIGN_TOOL_RUNTIME", "_STATE_PATH"),
    ("Local", "ShellBackend"),
)


def test_legacy_backend_paths_are_removed() -> None:
    for path in REMOVED_PATHS:
        assert not Path(path).exists(), path


def test_current_agent_server_source_does_not_reference_legacy_backend_terms() -> None:
    roots = [Path("app"), Path("tests/agent"), Path("tests/test_langgraph_config.py")]
    texts = []
    for root in roots:
        if root.is_file():
            texts.append(root.read_text(encoding="utf-8"))
        elif root.exists():
            texts.extend(path.read_text(encoding="utf-8") for path in root.rglob("*.py"))
    joined = "\n".join(texts)
    for parts in FORBIDDEN_TEXT_PARTS:
        token = "".join(parts)
        assert token not in joined, token


def test_task_scoped_backend_uses_the_official_deepagents_extension_point() -> None:
    from deepagents.backends.protocol import SandboxBackendProtocol

    from app.agent.params.backend.lazy_workspace import LazyWorkspaceBackend

    assert issubclass(LazyWorkspaceBackend, SandboxBackendProtocol)
