use std::{fs, path::PathBuf};

use opendesign_desktop_host::services::{
    plugin_catalog::{install_plugin_with_runtime, list_plugins_from},
    rfem_runtime::RfemInstallRuntime,
    tool_registry_store::ToolRegistryStore,
};

const RFEM_ID: &str = "dlubal-rfem-mcp_server";

fn copy_rfem_package(target: &std::path::Path) {
    fs::create_dir_all(target.join("dlubal_rfem_mcp_server")).expect("package");
    let source = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../packages/mcp-servers/dlubal-rfem/manifest.json");
    fs::copy(source, target.join("manifest.json")).expect("manifest");
    fs::write(target.join("server.py"), "").expect("server");
}

#[tokio::test]
async fn catalog_moves_from_not_installed_to_installed_idempotently() {
    let temp = tempfile::tempdir().expect("temp");
    let package = temp.path().join("dlubal-rfem");
    copy_rfem_package(&package);
    let python = temp.path().join("python.exe");
    fs::write(&python, "").expect("python");
    let store = ToolRegistryStore::new(temp.path().join("current.json"));

    let before = list_plugins_from(&store, &package).expect("catalog");
    assert_eq!(before[0].install_state, "not_installed");

    let runtime = RfemInstallRuntime {
        python,
        package_dir: package.clone(),
    };
    install_plugin_with_runtime(RFEM_ID, &runtime, &store, false)
        .await
        .expect("install");
    store
        .set_tool_enabled(RFEM_ID, "dlubal_rfem_run_calculation", false)
        .expect("disable");
    install_plugin_with_runtime(RFEM_ID, &runtime, &store, false)
        .await
        .expect("repeat install");

    let after = list_plugins_from(&store, &package).expect("catalog");
    assert_eq!(after[0].install_state, "installed");
    let snapshot = store.read_or_default().expect("registry");
    assert!(
        !snapshot
            .tools
            .iter()
            .find(|tool| tool.name == "dlubal_rfem_run_calculation")
            .expect("calculation tool")
            .enabled
    );
}
