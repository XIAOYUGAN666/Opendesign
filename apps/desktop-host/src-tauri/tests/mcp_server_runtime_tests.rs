use std::{
    collections::BTreeMap,
    ffi::OsString,
    io::{Read, Write},
    net::TcpListener,
    path::PathBuf,
    sync::Arc,
    thread,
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

#[derive(Debug)]
struct ReadyMcpServerAdapter {
    server_id: String,
    endpoint: String,
    package_dir: PathBuf,
}

impl McpServerRuntimeAdapter for ReadyMcpServerAdapter {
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
                program: PathBuf::from("cmd"),
                args: vec![
                    "/C".to_string(),
                    "ping -n 3 127.0.0.1 >NUL".to_string(),
                ],
                cwd: self.package_dir.clone(),
                env: BTreeMap::<String, OsString>::new(),
            },
            endpoint: self.endpoint.clone(),
        })
    }

    fn health_spec(&self) -> Result<McpServerHealthSpec> {
        Ok(McpServerHealthSpec {
            endpoint: self.endpoint.clone(),
            readiness_error: format!("{} is not ready", self.server_id),
        })
    }
}

#[tokio::test]
async fn start_does_not_write_desktop_mcp_config_file() {
    let previous_appdata = std::env::var_os("APPDATA");
    let temp = tempfile::tempdir().expect("temp");
    std::env::set_var("APPDATA", temp.path());

    let (endpoint, handle) = spawn_fake_mcp_server(vec![
        fake_initialize_response(),
        fake_initialized_response(),
        fake_tools_list_response(0),
    ]);

    let mut registry = McpServerRuntimeRegistry::new();
    registry
        .register(Arc::new(ReadyMcpServerAdapter {
            server_id: "server-ready".to_string(),
            endpoint,
            package_dir: temp.path().to_path_buf(),
        }))
        .expect("register server");

    let snapshot =
        start_mcp_server_with_registry("server-ready", &registry, Duration::from_secs(1))
            .await
            .expect("start snapshot");

    restore_env("APPDATA", previous_appdata);
    handle.join().expect("fake server");

    assert_eq!(snapshot.status, "running");
    assert!(!temp.path().join("OpenDesign").exists());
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

fn spawn_fake_mcp_server(responses: Vec<String>) -> (String, thread::JoinHandle<()>) {
    let listener = TcpListener::bind("127.0.0.1:0").expect("listener");
    let port = listener.local_addr().expect("address").port();
    let handle = thread::spawn(move || {
        for response in responses {
            let (mut stream, _) = listener.accept().expect("accept");
            let mut buffer = [0_u8; 4096];
            let _ = stream.read(&mut buffer).expect("read request");
            stream
                .write_all(response.as_bytes())
                .expect("write response");
        }
    });
    (format!("http://127.0.0.1:{port}/mcp"), handle)
}

fn fake_initialize_response() -> String {
    let body = r#"{"jsonrpc":"2.0","id":1,"result":{"protocolVersion":"2025-03-26","capabilities":{},"serverInfo":{"name":"fake","version":"0.1.0"}}}"#;
    format!(
        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nMcp-Session-Id: test-session\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        body.len(),
        body
    )
}

fn fake_initialized_response() -> String {
    "HTTP/1.1 202 Accepted\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".to_string()
}

fn fake_tools_list_response(tool_count: usize) -> String {
    let tools = (0..tool_count)
        .map(|index| {
            format!(
                r#"{{"name":"tool_{index}","description":"Tool {index}","inputSchema":{{"type":"object"}}}}"#
            )
        })
        .collect::<Vec<_>>()
        .join(",");
    fake_json_response(&format!(
        r#"{{"jsonrpc":"2.0","id":2,"result":{{"tools":[{tools}]}}}}"#
    ))
}

fn fake_json_response(body: &str) -> String {
    format!(
        "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{}",
        body.len(),
        body
    )
}

fn restore_env(name: &str, previous: Option<OsString>) {
    if let Some(value) = previous {
        std::env::set_var(name, value);
    } else {
        std::env::remove_var(name);
    }
}
