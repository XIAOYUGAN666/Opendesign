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
    rfem_runtime::{
        default_rfem_env_file_path, default_rfem_python_path, resolve_rfem_runtime_from,
    },
};

#[test]
fn defaults_rfem_mcp_python_to_package_venv() {
    assert!(default_rfem_python_path()
        .ends_with("apps/mcp-servers/dlubal-rfem/.venv/Scripts/python.exe"));
}

#[test]
fn defaults_rfem_mcp_env_to_package_env() {
    assert!(default_rfem_env_file_path().ends_with("apps/mcp-servers/dlubal-rfem/.env"));
}

#[test]
fn chooses_rfem_mcp_python_and_package_env() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp
        .path()
        .join("apps/mcp-servers/dlubal-rfem/.venv/Scripts/python.exe");
    let package_dir = temp.path().join("apps/mcp-servers/dlubal-rfem");
    let env_file = package_dir.join(".env");
    fs::create_dir_all(python.parent().expect("python parent")).expect("python parent");
    fs::create_dir_all(&package_dir).expect("package dir");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=secret").expect("env");

    let runtime =
        resolve_rfem_runtime_from(vec![python.clone()], package_dir.clone(), env_file.clone())
            .expect("runtime");

    assert_eq!(runtime.python, python);
    assert_eq!(runtime.package_dir, package_dir);
    assert_eq!(runtime.env_file, env_file);
}

#[test]
fn rejects_missing_runtime_paths() {
    let result = resolve_rfem_runtime_from(
        vec![PathBuf::from("missing-python")],
        PathBuf::from("missing-package"),
        PathBuf::from("missing.env"),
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
    let env_file = package_dir.join(".env");
    fs::create_dir_all(&package_dir).expect("package");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=must-not-expand").expect("env");
    let runtime =
        resolve_rfem_runtime_from(vec![python], package_dir, env_file.clone()).expect("runtime");

    let spec = runtime.launch_spec(8765);

    assert_eq!(
        spec.env.get("OPENDESIGN_ENV_FILE"),
        Some(&env_file.into_os_string())
    );
    assert_eq!(spec.env.get("PORT"), Some(&"8765".into()));
    assert_eq!(spec.env.get("PYTHONUNBUFFERED"), Some(&"1".into()));
    assert_eq!(
        spec.env.keys().map(String::as_str).collect::<Vec<_>>(),
        vec!["OPENDESIGN_ENV_FILE", "PORT", "PYTHONUNBUFFERED"]
    );
    assert!(!spec.env.contains_key("DLUBAL_RFEM_API_KEY"));
    assert!(!spec.env.contains_key("OPENDESIGN_RFEM_MCP_PORT"));
    assert!(!spec.env.contains_key("PYTHONPATH"));
    assert_eq!(spec.args, vec!["server.py".to_string()]);
}

#[test]
fn rfem_preflight_import_check_uses_new_package_name() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join("python.exe");
    let package_dir = temp.path().join("dlubal-rfem");
    let env_file = package_dir.join(".env");
    fs::create_dir_all(&package_dir).expect("package");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=secret").expect("env");
    let runtime = resolve_rfem_runtime_from(vec![python], package_dir, env_file).expect("runtime");

    let check = runtime.preflight_spec().args.join(" ");

    assert!(check.contains("from dlubal_rfem_mcp.server import create_app"));
    assert!(!check.contains("dlubal_rfem_mcp_server"));
}

#[test]
fn configuration_check_reports_actionable_missing_key_without_file_contents() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join("python.exe");
    let package_dir = temp.path().join("dlubal-rfem");
    let env_file = package_dir.join(".env");
    fs::create_dir_all(&package_dir).expect("package");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(
        &env_file,
        "DLUBAL_RFEM_API_KEY=   \nOTHER_SECRET=must-not-leak",
    )
    .expect("env");
    let runtime =
        resolve_rfem_runtime_from(vec![python], package_dir, env_file.clone()).expect("runtime");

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
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=file-key").expect("env");
    let runtime = resolve_rfem_runtime_from(vec![python], package_dir, env_file).expect("runtime");

    runtime
        .validate_configuration_from(None)
        .expect("file key accepted");
    runtime
        .validate_configuration_from(Some("process-key"))
        .expect("process override accepted");
}

#[test]
fn configuration_check_ignores_dlubal_api_key_env() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join("python.exe");
    let package_dir = temp.path().join("dlubal-rfem");
    let env_file = temp.path().join(".env");
    fs::create_dir_all(&package_dir).expect("package");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=\n").expect("env");
    let runtime = resolve_rfem_runtime_from(vec![python], package_dir, env_file).expect("runtime");

    let error = runtime
        .validate_configuration_from_sources(None, Some("official-process-key"), false)
        .expect_err("DLUBAL_API_KEY must not satisfy RFEM auth")
        .to_string();

    assert!(error.contains("DLUBAL_RFEM_API_KEY"));
}

#[test]
fn configuration_check_accepts_local_app_data_config_ini() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join("python.exe");
    let package_dir = temp.path().join("dlubal-rfem");
    let local_app_data = temp.path().join("AppData/Local");
    let config_dir = local_app_data.join("Dlubal/api");
    let env_file = temp.path().join(".env");
    fs::create_dir_all(&config_dir).expect("config dir");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY_NAME=desktop\n").expect("env");
    fs::write(
        config_dir.join("config.ini"),
        "[api_keys]\ndesktop=official-ini-key\n",
    )
    .expect("config");
    let runtime = resolve_rfem_runtime_from(vec![python], package_dir, env_file).expect("runtime");
    let previous = std::env::var_os("LOCALAPPDATA");
    std::env::set_var("LOCALAPPDATA", &local_app_data);

    runtime
        .validate_configuration_from_sources(None, None, true)
        .expect("official config.ini key accepted");

    restore_env("LOCALAPPDATA", previous);
}

#[test]
fn configuration_check_accepts_legacy_install_config_ini_from_rfem_exe_path() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join("python.exe");
    let package_dir = temp.path().join("dlubal-rfem");
    let rfem_exe = temp.path().join("RFEM 6.14/bin/RFEM6.exe");
    let config_dir = rfem_exe
        .parent()
        .expect("rfem bin")
        .join("Lib/site-packages/dlubal/api");
    let env_file = temp.path().join(".env");
    fs::create_dir_all(&config_dir).expect("config dir");
    fs::create_dir_all(&package_dir).expect("package");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(&rfem_exe, "").expect("rfem exe");
    fs::write(
        &env_file,
        format!(
            "DLUBAL_RFEM_API_KEY_NAME=desktop\nDLUBAL_RFEM_EXE_PATH={}\n",
            rfem_exe.display()
        ),
    )
    .expect("env");
    fs::write(
        config_dir.join("config.ini"),
        "[api_keys]\ndesktop=legacy-ini-key\n",
    )
    .expect("config");
    let runtime = resolve_rfem_runtime_from(vec![python], package_dir, env_file).expect("runtime");

    runtime
        .validate_configuration_from_sources(None, None, true)
        .expect("legacy config.ini key accepted");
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
        fake_tools_list_response(0),
    ]);

    assert!(wait_for_mcp_tools_endpoint(&endpoint, Duration::from_secs(1)).await);

    handle.join().expect("fake server");
}

#[tokio::test]
async fn mcp_readiness_rejects_open_port_without_tools_list() {
    let (endpoint, handle) = spawn_fake_mcp_server(vec![fake_json_response(
        r#"{"jsonrpc":"2.0","id":1,"result":{}}"#,
    )]);

    assert!(!wait_for_mcp_tools_endpoint(&endpoint, Duration::from_millis(200)).await);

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

fn restore_env(name: &str, previous: Option<std::ffi::OsString>) {
    if let Some(value) = previous {
        std::env::set_var(name, value);
    } else {
        std::env::remove_var(name);
    }
}
