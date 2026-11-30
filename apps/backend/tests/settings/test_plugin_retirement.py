"""The desktop consumes installed artifacts, not duplicate Provider projects."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[4]


def test_main_repo_has_no_provider_source_dependency():
    assert not (ROOT / "apps/backend/plugins").exists(), (
        "retired Provider source/build directory remains in the main repository"
    )
    assert not (ROOT / ".github/workflows/build-dlubal-rfem-plugin.yml").exists()
    setup = (ROOT / "scripts/sync-python-environments.ps1").read_text(
        encoding="utf-8"
    )
    assert "devRfem" not in setup
    assert "Install-RfemDevDependencies" not in setup


def test_native_plugin_module_contains_only_credential_input():
    plugins = ROOT / "apps/desktop/src-tauri/src/plugins"
    assert {part.name for part in plugins.iterdir()} == {"mod.rs", "credentials.rs", "credential_commands.rs"}


def test_runtime_exports_no_host_publication_or_standalone_skill_routes():
    from src.interfaces.langgraph.routes.plugin_management import routes

    paths = {route.path for route in routes}
    assert "/plugin-runtime/catalog" in paths
    assert "/plugin-runtime/host-snapshot" not in paths
    assert not any(path.startswith("/skill-runtime") for path in paths)
