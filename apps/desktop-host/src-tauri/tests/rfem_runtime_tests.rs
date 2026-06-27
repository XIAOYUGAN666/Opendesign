use std::{
    fs,
    io::{Read, Write},
    net::TcpListener,
    path::PathBuf,
    thread,
    time::Duration,
};

use opendesign_desktop_host::services::{
    health_check::{wait_for_mcp_tools_endpoint, wait_for_tcp_port},
    rfem_runtime::resolve_rfem_runtime_from,
};

#[test]
fn chooses_dedicated_rfem_mcp_python_and_shared_env() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp
        .path()
        .join(".venvs/dlubal-rfem-mcp/Scripts/python.exe");
    let package_dir = temp.path().join("packages/mcp-servers/dlubal-rfem");
    let env_file = temp.path().join("apps/agent-server/.env");
    let history_path = temp.path().join("OpenDesign/tool-history/recent.json");
    fs::create_dir_all(python.parent().expect("python parent")).expect("python parent");
    fs::create_dir_all(&package_dir).expect("package dir");
    fs::create_dir_all(env_file.parent().expect("env parent")).expect("env parent");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(package_dir.join("manifest.json"), "{}").expect("manifest");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=secret").expect("env");

    let runtime = resolve_rfem_runtime_from(
        vec![python.clone()],
        package_dir.clone(),
        env_file.clone(),
        history_path.clone(),
    )
    .expect("runtime");

    assert_eq!(runtime.python, python);
    assert_eq!(runtime.package_dir, package_dir);
    assert_eq!(runtime.env_file, env_file);
    assert_eq!(runtime.history_path, history_path);
}

#[test]
fn rejects_missing_runtime_paths() {
    let result = resolve_rfem_runtime_from(
        vec![PathBuf::from("missing-python")],
        PathBuf::from("missing-package"),
        PathBuf::from("missing.env"),
        PathBuf::from("history.json"),
    );

    assert!(result
        .expect_err("missing runtime must fail")
        .to_string()
        .contains("RFEM MCP runtime"));
}

#[test]
fn launch_spec_passes_env_file_path_without_expanding_secret() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join("python.exe");
    let package_dir = temp.path().join("dlubal-rfem");
    let env_file = temp.path().join("agent-server/.env");
    fs::create_dir_all(&package_dir).expect("package");
    fs::create_dir_all(env_file.parent().expect("env parent")).expect("env parent");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(package_dir.join("manifest.json"), "{}").expect("manifest");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=must-not-expand").expect("env");
    let runtime = resolve_rfem_runtime_from(
        vec![python],
        package_dir,
        env_file.clone(),
        temp.path().join("history.json"),
    )
    .expect("runtime");

    let spec = runtime.launch_spec(8765);

    assert_eq!(
        spec.env.get("OPENDESIGN_ENV_FILE"),
        Some(&env_file.into_os_string())
    );
    assert_eq!(spec.env.get("PORT"), Some(&"8765".into()));
    assert!(!spec.env.contains_key("DLUBAL_RFEM_API_KEY"));
    assert!(!spec.env.contains_key("OPENDESIGN_RFEM_MCP_PORT"));
    assert!(!spec.env.contains_key("PYTHONPATH"));
    assert_eq!(spec.args, vec!["server.py".to_string()]);
}

#[test]
fn configuration_check_reports_actionable_missing_key_without_file_contents() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join("python.exe");
    let package_dir = temp.path().join("dlubal-rfem");
    let env_file = temp.path().join("agent-server/.env");
    fs::create_dir_all(&package_dir).expect("package");
    fs::create_dir_all(env_file.parent().expect("env parent")).expect("env parent");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(package_dir.join("manifest.json"), "{}").expect("manifest");
    fs::write(
        &env_file,
        "DLUBAL_RFEM_API_KEY=   \nOTHER_SECRET=must-not-leak",
    )
    .expect("env");
    let runtime = resolve_rfem_runtime_from(
        vec![python],
        package_dir,
        env_file.clone(),
        temp.path().join("history.json"),
    )
    .expect("runtime");

    let error = runtime
        .validate_configuration_from(None)
        .expect_err("empty key must fail")
        .to_string();

    assert!(error.contains("DLUBAL_RFEM_API_KEY"));
    assert!(error.contains(&env_file.display().to_string()));
    assert!(!error.contains("must-not-leak"));
}

#[test]
fn configuration_check_accepts_process_override_or_env_file_key() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join("python.exe");
    let package_dir = temp.path().join("dlubal-rfem");
    let env_file = temp.path().join(".env");
    fs::create_dir_all(&package_dir).expect("package");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(package_dir.join("manifest.json"), "{}").expect("manifest");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=file-key").expect("env");
    let runtime = resolve_rfem_runtime_from(
        vec![python],
        package_dir,
        env_file,
        temp.path().join("history.json"),
    )
    .expect("runtime");

    runtime
        .validate_configuration_from(None)
        .expect("file key accepted");
    runtime
        .validate_configuration_from(Some("process-key"))
        .expect("process override accepted");
}

#[tokio::test]
async fn tcp_readiness_detects_open_and_closed_ports() {
    let listener = TcpListener::bind("127.0.0.1:0").expect("listener");
    let port = listener.local_addr().expect("address").port();
    assert!(wait_for_tcp_port(port, Duration::from_millis(100)).await);
    drop(listener);

    assert!(!wait_for_tcp_port(port, Duration::from_millis(50)).await);
}

#[tokio::test]
async fn mcp_readiness_requires_successful_tools_list() {
    let (endpoint, handle) = spawn_fake_mcp_server(vec![
        fake_initialize_response(),
        fake_initialized_response(),
        fake_tools_list_response(2),
    ]);

    assert!(wait_for_mcp_tools_endpoint(&endpoint, Duration::from_secs(1), 2).await);

    handle.join().expect("fake server");
}

#[tokio::test]
async fn mcp_readiness_rejects_open_port_without_tools_list() {
    let (endpoint, handle) = spawn_fake_mcp_server(vec![fake_json_response(
        r#"{"jsonrpc":"2.0","id":1,"result":{}}"#,
    )]);

    assert!(!wait_for_mcp_tools_endpoint(&endpoint, Duration::from_millis(200), 1).await);

    handle.join().expect("fake server");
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
        .map(|index| format!(r#"{{"name":"tool_{index}","description":"Tool {index}","inputSchema":{{"type":"object"}}}}"#))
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
