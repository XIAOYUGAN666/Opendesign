use std::{collections::BTreeMap, ffi::OsString, path::PathBuf, sync::Arc, time::Duration};

use anyhow::Result;
use opendesign_desktop_host::services::{
    mcp_server_runtime::{
        official_mcp_config_document, McpServerHealthSpec, McpServerInstallResult,
        McpServerLaunchSpec, McpServerProcessSpec, McpServerRuntimeAdapter,
    },
    mcp_server_runtime_registry::{
        install_mcp_server_with_registry, refresh_mcp_server_health_with_registry,
        start_mcp_server_with_registry, stop_mcp_server_with_registry, McpServerRuntimeRegistry,
    },
};

#[test]
fn running_mcp_server_exports_only_official_mcp_config() {
    let config = official_mcp_config_document("server-a", "http://127.0.0.1:8765/mcp");

    assert_eq!(config["servers"]["server-a"]["transport"], "http");
    assert_eq!(
        config["servers"]["server-a"]["url"],
        "http://127.0.0.1:8765/mcp"
    );
    assert!(config["servers"]["server-a"].get("command").is_none());
    assert!(config["servers"]["server-a"].get("cwd").is_none());
    assert!(config["servers"]["server-a"].get("env").is_none());
    assert!(config["servers"]["server-a"].get("port").is_none());
}

#[derive(Debug)]
struct FakeMcpServerAdapter {
    server_id: String,
    package_dir: PathBuf,
}

impl McpServerRuntimeAdapter for FakeMcpServerAdapter {
    fn server_id(&self) -> &str {
        &self.server_id
    }

    fn install(&self) -> Result<McpServerInstallResult> {
        Ok(McpServerInstallResult { preflight: None })
    }

    fn launch_spec(&self) -> Result<McpServerLaunchSpec> {
        Ok(McpServerLaunchSpec {
            preflight: None,
            process: McpServerProcessSpec {
                program: self.package_dir.join("missing-mcp-server-executable"),
                args: vec![self.server_id.clone()],
                cwd: self.package_dir.clone(),
                env: BTreeMap::<String, OsString>::new(),
            },
            endpoint: format!("http://127.0.0.1/{}/mcp", self.server_id),
        })
    }

    fn health_spec(&self) -> Result<McpServerHealthSpec> {
        Ok(McpServerHealthSpec {
            endpoint: format!("http://127.0.0.1/{}/mcp", self.server_id),
            readiness_error: format!("{} is not ready", self.server_id),
        })
    }
}

#[tokio::test]
async fn install_supports_registered_mcp_servers() {
    let temp = tempfile::tempdir().expect("temp");
    let mut registry = McpServerRuntimeRegistry::new();

    for server_id in ["server-a", "server-b"] {
        let package_dir = temp.path().join(server_id);
        registry
            .register(Arc::new(FakeMcpServerAdapter {
                server_id: server_id.to_string(),
                package_dir,
            }))
            .expect("register server");
        let snapshot = install_mcp_server_with_registry(server_id, &registry, false)
            .await
            .expect("install server");

        assert_eq!(snapshot.server_id, server_id);
        assert_eq!(snapshot.status, "stopped");
        assert!(snapshot.url.is_none());
    }
}

#[tokio::test]
async fn start_stop_and_health_return_lifecycle_snapshots() {
    let temp = tempfile::tempdir().expect("temp");
    let package_dir = temp.path().join("server-b");
    let mut registry = McpServerRuntimeRegistry::new();
    registry
        .register(Arc::new(FakeMcpServerAdapter {
            server_id: "server-b".to_string(),
            package_dir,
        }))
        .expect("register server");

    let start_snapshot =
        start_mcp_server_with_registry("server-b", &registry, Duration::from_millis(10))
            .await
            .expect("start snapshot");
    assert_eq!(start_snapshot.server_id, "server-b");
    assert_eq!(start_snapshot.status, "error");
    assert!(start_snapshot.error.is_some());

    let stop_snapshot = stop_mcp_server_with_registry("server-b", &registry)
        .await
        .expect("stop server");
    assert_eq!(stop_snapshot.status, "stopped");

    let health_snapshot =
        refresh_mcp_server_health_with_registry("server-b", &registry, Duration::from_millis(10))
            .await
            .expect("refresh health");
    assert_eq!(health_snapshot.status, "stopped");
}

#[test]
fn registry_rejects_duplicate_mcp_server_adapter_registration() {
    let temp = tempfile::tempdir().expect("temp");
    let package_dir = temp.path().join("server-a");
    let mut registry = McpServerRuntimeRegistry::new();

    registry
        .register(Arc::new(FakeMcpServerAdapter {
            server_id: "server-a".to_string(),
            package_dir: package_dir.clone(),
        }))
        .expect("first registration");
    let error = registry
        .register(Arc::new(FakeMcpServerAdapter {
            server_id: "server-a".to_string(),
            package_dir,
        }))
        .expect_err("duplicate registration must fail")
        .to_string();

    assert!(error.contains("server-a"));
    assert!(error.contains("already registered"));
}
