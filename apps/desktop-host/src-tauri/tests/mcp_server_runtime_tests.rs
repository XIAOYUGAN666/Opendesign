use std::{
    collections::BTreeMap,
    ffi::OsString,
    fs,
    path::{Path, PathBuf},
    sync::Arc,
    time::Duration,
};

use anyhow::Result;
use opendesign_desktop_host::services::{
    mcp_server_runtime::{
        McpServerHealthSpec, McpServerInstallResult, McpServerLaunchSpec, McpServerProcessSpec,
        McpServerRuntimeAdapter,
    },
    mcp_server_runtime_registry::{
        install_mcp_server_with_registry, refresh_mcp_server_health_with_registry,
        start_mcp_server_with_registry, stop_mcp_server_with_registry, McpServerRuntimeRegistry,
    },
};

#[test]
fn running_mcp_server_exports_only_official_mcp_config() {
    let config = opendesign_desktop_host::services::mcp_server_runtime::official_mcp_config(
        "127.0.0.1",
        8765,
        "/mcp",
    );

    assert_eq!(config["transport"], "http");
    assert_eq!(config["url"], "http://127.0.0.1:8765/mcp");
    assert!(config.get("command").is_none());
    assert!(config.get("cwd").is_none());
    assert!(config.get("env").is_none());
    assert!(config.get("port").is_none());
}

#[derive(Debug)]
struct FakeMcpServerAdapter {
    server_id: String,
    manifest_path: PathBuf,
}

impl McpServerRuntimeAdapter for FakeMcpServerAdapter {
    fn server_id(&self) -> &str {
        &self.server_id
    }

    fn manifest_path(&self) -> PathBuf {
        self.manifest_path.clone()
    }

    fn install(&self) -> Result<McpServerInstallResult> {
        Ok(McpServerInstallResult {
            manifest_path: self.manifest_path.clone(),
            preflight: None,
        })
    }

    fn launch_spec(&self) -> Result<McpServerLaunchSpec> {
        Ok(McpServerLaunchSpec {
            preflight: None,
            process: McpServerProcessSpec {
                program: self
                    .manifest_path
                    .parent()
                    .expect("server dir")
                    .join("missing-mcp-server-executable"),
                args: vec![self.server_id.clone()],
                cwd: self
                    .manifest_path
                    .parent()
                    .expect("server dir")
                    .to_path_buf(),
                env: BTreeMap::<String, OsString>::new(),
            },
            endpoint: format!("http://127.0.0.1/{}/mcp", self.server_id),
        })
    }

    fn health_spec(&self) -> Result<McpServerHealthSpec> {
        Ok(McpServerHealthSpec {
            endpoint: format!("http://127.0.0.1/{}/mcp", self.server_id),
            expected_tool_count: 1,
            readiness_error: format!("{} is not ready", self.server_id),
        })
    }
}

#[tokio::test]
async fn install_supports_registered_mcp_servers() {
    let temp = tempfile::tempdir().expect("temp");
    let mut registry = McpServerRuntimeRegistry::new();

    for server_id in ["server-a", "server-b"] {
        let manifest_path = write_manifest(temp.path(), server_id);
        registry
            .register(Arc::new(FakeMcpServerAdapter {
                server_id: server_id.to_string(),
                manifest_path,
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
    let manifest_path = write_manifest(temp.path(), "server-b");
    let mut registry = McpServerRuntimeRegistry::new();
    registry
        .register(Arc::new(FakeMcpServerAdapter {
            server_id: "server-b".to_string(),
            manifest_path,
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
    let manifest_path = write_manifest(temp.path(), "server-a");
    let mut registry = McpServerRuntimeRegistry::new();

    registry
        .register(Arc::new(FakeMcpServerAdapter {
            server_id: "server-a".to_string(),
            manifest_path: manifest_path.clone(),
        }))
        .expect("first registration");
    let error = registry
        .register(Arc::new(FakeMcpServerAdapter {
            server_id: "server-a".to_string(),
            manifest_path,
        }))
        .expect_err("duplicate registration must fail")
        .to_string();

    assert!(error.contains("server-a"));
    assert!(error.contains("already registered"));
}

fn write_manifest(root: &Path, server_id: &str) -> PathBuf {
    let server_dir = root.join(server_id);
    fs::create_dir_all(&server_dir).expect("server dir");
    let manifest_path = server_dir.join("manifest.json");
    fs::write(
        &manifest_path,
        serde_json::to_string_pretty(&serde_json::json!({
            "id": server_id,
            "name": server_id,
            "version": "0.1.0",
            "description": "Fake MCP server.",
            "transport": {
                "type": "http",
                "endpointMode": "streamable_http",
                "host": "127.0.0.1",
                "portEnv": "PORT",
                "path": "/mcp"
            },
            "tools": [
                {
                    "name": format!("{server_id}_read"),
                    "displayName": "Read",
                    "category": "read",
                    "risk": "read",
                    "enabledByDefault": true,
                    "description": "Read server state.",
                    "interrupt": {
                        "required": false
                    }
                }
            ]
        }))
        .expect("manifest json"),
    )
    .expect("write manifest");
    manifest_path
}
