use std::{fs, path::PathBuf};

use opendesign_desktop_host::services::plugin_catalog::list_plugins_from;

fn copy_rfem_package(target: &std::path::Path, include_server: bool) {
    fs::create_dir_all(target.join("dlubal_rfem_mcp_server")).expect("package");
    let source = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../packages/mcp-servers/dlubal-rfem/manifest.json");
    fs::copy(source, target.join("manifest.json")).expect("manifest");
    if include_server {
        fs::write(target.join("server.py"), "").expect("server");
    }
}

#[test]
fn catalog_reads_mcp_manifest_and_local_package_state() {
    let temp = tempfile::tempdir().expect("temp");
    let package = temp.path().join("dlubal-rfem");
    copy_rfem_package(&package, false);

    let before = list_plugins_from(&package).expect("catalog");
    assert_eq!(before[0].id, "dlubal-rfem-mcp_server");
    assert_eq!(before[0].kind, "mcp");
    assert_eq!(before[0].install_state, "not_installed");

    fs::write(package.join("server.py"), "").expect("server");

    let after = list_plugins_from(&package).expect("catalog");
    assert_eq!(after[0].install_state, "installed");
}
