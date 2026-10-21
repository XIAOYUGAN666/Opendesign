"""The desktop consumes installed artifacts, not duplicate Provider projects."""

from pathlib import Path


ROOT = Path(__file__).resolve().parents[5]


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


def test_core_has_no_plugin_name_registration():
    manager = (
        ROOT / "apps/desktop/src-tauri/src/plugins/manager.rs"
    ).read_text(encoding="utf-8")
    assert "enum PackageRef" not in manager
    assert "struct PackageRegistry" not in manager
    assert "struct RuntimeState" not in manager
    assert "with_registered_packages(self.packages.package_ids())" not in manager


def test_host_credentials_and_operations_have_one_generic_owner():
    plugins = ROOT / "apps/desktop/src-tauri/src/plugins"
    secrets = (plugins / "host/secrets.rs").read_text(encoding="utf-8")
    operations = (plugins / "operation.rs").read_text(encoding="utf-8")
    assert not (plugins / "dlubal_rfem/secrets.rs").exists()
    assert "OwnedConnector" not in secrets
    assert "struct PluginOperationV2" not in operations
    assert "enum PluginPackageIdV2" not in operations
