use std::fs;

use opendesign_desktop_host::services::{
    connector_instance_registry::remove_connector_instance_id,
    plugin_catalog::list_plugins_from_with_registry,
};

fn copy_rfem_package(target: &std::path::Path, include_server: bool) {
    fs::create_dir_all(target.join("dlubal_rfem_mcp")).expect("package");
    fs::write(
        target.join("pyproject.toml"),
        r#"[project]
name = "opendesign-dlubal-rfem-mcp"
version = "0.2.0"
description = "Dlubal RFEM FastMCP server"
"#,
    )
    .expect("pyproject");
    if include_server {
        fs::write(target.join("dlubal_rfem_mcp").join("__main__.py"), "").expect("entrypoint");
    }
}

#[test]
fn catalog_uses_connector_registry_for_logical_install_state() {
    let temp = tempfile::tempdir().expect("temp");
    let package = temp.path().join("dlubal-rfem");
    let app_data = temp.path().join("app-data");
    copy_rfem_package(&package, false);

    let before = list_plugins_from_with_registry(&package, &app_data).expect("catalog");
    assert_eq!(before[0].id, "dlubal-rfem-mcp_server");
    assert_eq!(before[0].name, "opendesign-dlubal-rfem-mcp");
    assert_eq!(before[0].version, "0.2.0");
    assert_eq!(before[0].description, "Dlubal RFEM FastMCP server");
    assert_eq!(before[0].kind, "mcp");
    assert_eq!(before[0].install_state, "not_installed");
    assert!(before[0].connector_instance_id.is_none());

    fs::write(package.join("dlubal_rfem_mcp").join("__main__.py"), "").expect("entrypoint");

    let after = list_plugins_from_with_registry(&package, &app_data).expect("catalog");
    assert_eq!(after[0].install_state, "installed");
    let connector_instance_id = after[0].connector_instance_id.clone().expect("instance id");

    remove_connector_instance_id(&app_data, "dlubal-rfem-mcp_server").expect("uninstall");
    let uninstalled = list_plugins_from_with_registry(&package, &app_data).expect("catalog");
    assert_eq!(uninstalled[0].install_state, "not_installed");
    assert!(uninstalled[0].connector_instance_id.is_none());
    assert!(connector_instance_id.starts_with("ci_"));
}
