use std::fs;

use opendesign_desktop_host::services::plugin_catalog::list_plugins_from;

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
fn catalog_reads_mcp_package_metadata_and_local_package_state() {
    let temp = tempfile::tempdir().expect("temp");
    let package = temp.path().join("dlubal-rfem");
    copy_rfem_package(&package, false);

    let before = list_plugins_from(&package).expect("catalog");
    assert_eq!(before[0].id, "dlubal-rfem-mcp_server");
    assert_eq!(before[0].name, "opendesign-dlubal-rfem-mcp");
    assert_eq!(before[0].version, "0.2.0");
    assert_eq!(before[0].description, "Dlubal RFEM FastMCP server");
    assert_eq!(before[0].kind, "mcp");
    assert_eq!(before[0].install_state, "not_installed");

    fs::write(package.join("dlubal_rfem_mcp").join("__main__.py"), "").expect("entrypoint");

    let after = list_plugins_from(&package).expect("catalog");
    assert_eq!(after[0].install_state, "installed");
}
