use std::{fs, net::TcpListener, path::PathBuf, time::Duration};

use opendesign_desktop_host::services::{
    health_check::wait_for_tcp_port, rfem_runtime::resolve_rfem_runtime_from,
};

#[test]
fn chooses_opendesign_python_rfem_package_and_shared_env() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join(".venv/Scripts/python.exe");
    let site_packages = temp.path().join("RFEM/bin/Lib/site-packages");
    let package_dir = temp.path().join("packages/mcp-servers/dlubal-rfem");
    let env_file = temp.path().join("apps/agent-server/.env");
    let history_path = temp.path().join("OpenDesign/tool-history/recent.json");
    fs::create_dir_all(python.parent().expect("python parent")).expect("python parent");
    fs::create_dir_all(&site_packages).expect("site packages");
    fs::create_dir_all(&package_dir).expect("package dir");
    fs::create_dir_all(env_file.parent().expect("env parent")).expect("env parent");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(package_dir.join("manifest.json"), "{}").expect("manifest");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=secret").expect("env");

    let runtime = resolve_rfem_runtime_from(
        vec![python.clone()],
        vec![site_packages.clone()],
        package_dir.clone(),
        env_file.clone(),
        history_path.clone(),
    )
    .expect("runtime");

    assert_eq!(runtime.python, python);
    assert_eq!(runtime.rfem_site_packages, site_packages);
    assert_eq!(runtime.package_dir, package_dir);
    assert_eq!(runtime.env_file, env_file);
    assert_eq!(runtime.history_path, history_path);
}

#[test]
fn rejects_missing_runtime_paths() {
    let result = resolve_rfem_runtime_from(
        vec![PathBuf::from("missing-python")],
        vec![PathBuf::from("missing-site-packages")],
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
    let site_packages = temp.path().join("site-packages");
    let package_dir = temp.path().join("dlubal-rfem");
    let env_file = temp.path().join("agent-server/.env");
    fs::create_dir_all(&site_packages).expect("site packages");
    fs::create_dir_all(&package_dir).expect("package");
    fs::create_dir_all(env_file.parent().expect("env parent")).expect("env parent");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(package_dir.join("manifest.json"), "{}").expect("manifest");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=must-not-expand").expect("env");
    let runtime = resolve_rfem_runtime_from(
        vec![python],
        vec![site_packages],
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
    assert!(!spec.env.contains_key("DLUBAL_RFEM_API_KEY"));
    assert!(spec.args.windows(2).any(|args| args == ["--port", "8765"]));
}

#[test]
fn configuration_check_reports_actionable_missing_key_without_file_contents() {
    let temp = tempfile::tempdir().expect("temp");
    let python = temp.path().join("python.exe");
    let site_packages = temp.path().join("site-packages");
    let package_dir = temp.path().join("dlubal-rfem");
    let env_file = temp.path().join("agent-server/.env");
    fs::create_dir_all(&site_packages).expect("site packages");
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
        vec![site_packages],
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
    let site_packages = temp.path().join("site-packages");
    let package_dir = temp.path().join("dlubal-rfem");
    let env_file = temp.path().join(".env");
    fs::create_dir_all(&site_packages).expect("site packages");
    fs::create_dir_all(&package_dir).expect("package");
    fs::write(&python, "").expect("python");
    fs::write(package_dir.join("server.py"), "").expect("server");
    fs::write(package_dir.join("manifest.json"), "{}").expect("manifest");
    fs::write(&env_file, "DLUBAL_RFEM_API_KEY=file-key").expect("env");
    let runtime = resolve_rfem_runtime_from(
        vec![python],
        vec![site_packages],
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
