import ast
from pathlib import Path

APP_ROOT = Path(__file__).resolve().parents[2] / "app"
LEGACY_IMPORT_PREFIXES = (
    "app.capabilities",
    "app.core",
    "app.knowledge",
    "app.mcp_runtime",
)


def test_modular_monolith_package_layout_exists() -> None:
    expected_packages = {
        "agent/tooling",
        "integrations/mcp",
        "modules/accounts",
        "modules/agents",
        "modules/approvals",
        "modules/artifacts",
        "modules/audit",
        "modules/connectors",
        "modules/conversations",
        "modules/evaluations",
        "modules/knowledge",
        "modules/marketplace",
        "modules/memory",
        "modules/notifications",
        "modules/projects",
        "modules/skills",
        "modules/usage",
        "modules/workflows",
        "platform/database",
        "platform/events",
        "platform/observability",
        "platform/security",
        "platform/storage",
    }

    missing = sorted(path for path in expected_packages if not (APP_ROOT / path).is_dir())
    assert missing == []


def test_legacy_top_level_packages_are_removed() -> None:
    legacy_packages = ["capabilities", "core", "knowledge", "mcp_runtime"]

    remaining = sorted(path for path in legacy_packages if (APP_ROOT / path).exists())
    assert remaining == []


def _layer_for(module_name: str) -> str | None:
    parts = module_name.split(".")
    if len(parts) < 2 or parts[0] != "app":
        return None
    if parts[1] == "modules" and len(parts) >= 3:
        return f"modules:{parts[2]}"
    if parts[1] in {"agent", "api", "integrations", "platform"}:
        return parts[1]
    return None


def _source_module(path: Path) -> str:
    relative = path.relative_to(APP_ROOT).with_suffix("")
    parts = list(relative.parts)
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(["app", *parts])


def _imports(path: Path) -> list[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    imported: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imported.extend(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.append(node.module)
    return imported


def test_application_imports_follow_layer_direction() -> None:
    violations: list[str] = []
    for path in APP_ROOT.rglob("*.py"):
        source_module = _source_module(path)
        source_layer = _layer_for(source_module)
        if source_layer is None:
            continue
        for target_module in _imports(path):
            if target_module.startswith(LEGACY_IMPORT_PREFIXES):
                violations.append(f"{source_module} imports legacy {target_module}")
                continue
            target_layer = _layer_for(target_module)
            if target_layer is None:
                continue

            allowed = False
            if source_layer == "platform":
                allowed = target_layer == "platform"
            elif source_layer == "integrations":
                allowed = target_layer in {"integrations", "platform"}
            elif source_layer.startswith("modules:"):
                allowed = target_layer in {source_layer, "integrations", "platform"}
                if target_layer.startswith("modules:") and target_layer != source_layer:
                    allowed = target_module.endswith(".service")
            elif source_layer == "agent":
                allowed = target_layer == "agent" or target_layer.startswith("modules:")
                allowed = allowed or target_layer in {"integrations", "platform"}
            elif source_layer == "api":
                allowed = target_layer in {"api", "agent"} or target_layer.startswith("modules:")

            if not allowed:
                violations.append(f"{source_module} -> {target_module}")

    assert violations == []


def test_modules_do_not_read_other_module_repositories() -> None:
    violations: list[str] = []
    for path in (APP_ROOT / "modules").rglob("*.py"):
        source_module = _source_module(path)
        source_layer = _layer_for(source_module)
        for target_module in _imports(path):
            target_layer = _layer_for(target_module)
            if (
                source_layer
                and target_layer
                and source_layer.startswith("modules:")
                and target_layer.startswith("modules:")
                and source_layer != target_layer
                and ".repository" in target_module
            ):
                violations.append(f"{source_module} -> {target_module}")
    assert violations == []


def test_global_technical_layer_packages_are_not_created() -> None:
    forbidden = ["models", "repositories", "services"]
    existing = sorted(name for name in forbidden if (APP_ROOT / name).exists())
    assert existing == []


def test_agent_tooling_does_not_depend_on_product_modules() -> None:
    tooling_root = APP_ROOT / "agent" / "tooling"
    violations: list[str] = []
    for path in tooling_root.rglob("*.py"):
        source_module = _source_module(path)
        for target_module in _imports(path):
            if target_module.startswith("app.modules"):
                violations.append(f"{source_module} -> {target_module}")
    assert violations == []
