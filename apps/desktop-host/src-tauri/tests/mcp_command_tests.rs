use std::{fs, sync::Arc, time::Duration};

use opendesign_desktop_host::services::{
    mcp_server_runtime_registry::{start_mcp_server_with_registry, McpServerRuntimeRegistry},
    rfem_runtime::{RfemMcpServerRuntimeAdapter, RfemRuntime, RFEM_MCP_SERVER_ID},
};

#[tokio::test]
async fn start_rejects_server_missing_from_registry() {
    let registry = McpServerRuntimeRegistry::new();

    let error =
        start_mcp_server_with_registry(RFEM_MCP_SERVER_ID, &registry, Duration::from_millis(10))
            .await
            .expect_err("not registered")
            .to_string();

    assert!(error.contains("not registered"));
    assert!(error.contains(RFEM_MCP_SERVER_ID));
}

#[tokio::test]
async fn missing_api_key_returns_actionable_mcp_error_snapshot() {
    let temp = tempfile::tempdir().expect("temp");
    let package_dir = temp.path().join("dlubal-rfem");
    fs::create_dir_all(&package_dir).expect("package");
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
    let mut registry = McpServerRuntimeRegistry::new();
    registry
        .register(Arc::new(RfemMcpServerRuntimeAdapter::from_runtime(
            runtime, 8765,
        )))
        .expect("register rfem");

    let snapshot =
        start_mcp_server_with_registry(RFEM_MCP_SERVER_ID, &registry, Duration::from_millis(10))
            .await
            .expect("error snapshot");

    assert_eq!(snapshot.status, "error");
    let error = snapshot.error.as_deref().expect("mcp error");
    assert!(error.contains("DLUBAL_RFEM_API_KEY"));
    assert!(error.contains(&env_file.display().to_string()));
    assert!(!error.contains("must-not-leak"));
}
