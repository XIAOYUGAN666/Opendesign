use std::{fs, path::PathBuf, time::Duration};

use opendesign_desktop_host::{
    commands::mcp_servers::{require_installed_provider, start_mcp_server_with_runtime},
    services::{rfem_runtime::RfemRuntime, tool_registry_store::ToolRegistryStore},
};

const RFEM_PROVIDER_ID: &str = "dlubal-rfem-mcp_server";

#[tokio::test]
async fn start_rejects_provider_missing_from_registry() {
    let temp = tempfile::tempdir().expect("temp");
    let store = ToolRegistryStore::new(temp.path().join("current.json"));

    let error = require_installed_provider(&store, RFEM_PROVIDER_ID)
        .expect_err("not installed")
        .to_string();

    assert!(error.contains("not installed"));
    assert!(error.contains(RFEM_PROVIDER_ID));
}

#[tokio::test]
async fn missing_api_key_returns_actionable_provider_error_snapshot() {
    let temp = tempfile::tempdir().expect("temp");
    let package_dir = temp.path().join("dlubal-rfem");
    fs::create_dir_all(&package_dir).expect("package");
    let source_manifest = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../packages/mcp-servers/dlubal-rfem/manifest.json");
    fs::copy(source_manifest, package_dir.join("manifest.json")).expect("manifest");
    fs::write(package_dir.join("server.py"), "").expect("server");
    let env_file = temp.path().join("agent-server/.env");
    fs::create_dir_all(env_file.parent().expect("env parent")).expect("env parent");
    fs::write(
        &env_file,
        "DLUBAL_RFEM_API_KEY=\nOTHER_SECRET=must-not-leak",
    )
    .expect("env");
    let runtime = RfemRuntime {
        python: temp.path().join("python.exe"),
        package_dir,
        env_file: env_file.clone(),
        history_path: temp.path().join("recent.json"),
    };
    let store = ToolRegistryStore::new(temp.path().join("current.json"));

    let snapshot = start_mcp_server_with_runtime(
        RFEM_PROVIDER_ID,
        &runtime,
        &store,
        8765,
        Duration::from_millis(10),
    )
    .await
    .expect("error snapshot");

    let provider = snapshot
        .providers
        .iter()
        .find(|provider| provider.id == RFEM_PROVIDER_ID)
        .expect("rfem provider");
    assert_eq!(provider.status, "error");
    let error = provider.error.as_deref().expect("provider error");
    assert!(error.contains("DLUBAL_RFEM_API_KEY"));
    assert!(error.contains(&env_file.display().to_string()));
    assert!(!error.contains("must-not-leak"));
}
