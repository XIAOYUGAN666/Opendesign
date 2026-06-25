use std::{fs, path::PathBuf};

use opendesign_desktop_host::{
    domain::provider_manifest::ProviderManifest,
    services::{
        capability_registry_store::CapabilityRegistryStore,
        plugin_catalog::list_plugins_from,
    },
};

fn copy_rfem_package(target: &std::path::Path) {
    fs::create_dir_all(target.join("dlubal_rfem_mcp_server")).expect("package");
    let source = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../packages/mcp-servers/dlubal-rfem/manifest.json");
    fs::copy(source, target.join("manifest.json")).expect("manifest");
    fs::write(target.join("server.py"), "").expect("server");
}

#[test]
fn catalog_moves_from_not_installed_to_installed_from_capability_registry() {
    let temp = tempfile::tempdir().expect("temp");
    let package = temp.path().join("dlubal-rfem");
    copy_rfem_package(&package);
    let store = CapabilityRegistryStore::new(temp.path().join("capabilities.json"));

    let before = list_plugins_from(&store, &package).expect("catalog");
    assert_eq!(before[0].install_state, "not_installed");

    let manifest = ProviderManifest::from_path(&package.join("manifest.json")).expect("manifest");
    store.register_manifest(&manifest).expect("install");
    store.register_manifest(&manifest).expect("repeat install");

    let after = list_plugins_from(&store, &package).expect("catalog");
    assert_eq!(after[0].install_state, "installed");
}
