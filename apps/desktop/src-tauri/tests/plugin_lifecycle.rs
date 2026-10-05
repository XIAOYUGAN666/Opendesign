use std::{path::PathBuf, process::Command, sync::Arc};

use desktop_core::plugins::{
    dlubal_rfem::{
        lifecycle::{ProviderLaunch, ProviderLifecycle},
        secrets::SecretValue,
    },
    host::types::PluginError,
};

fn provider_root() -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../backend/plugins/dlubal-rfem")
}

fn venv_python() -> PathBuf {
    provider_root().join(".venv/Scripts/python.exe")
}

fn test_python(root: &std::path::Path) -> PathBuf {
    let configuration = std::fs::read_to_string(provider_root().join(".venv/pyvenv.cfg")).unwrap();
    let base = PathBuf::from(
        configuration
            .lines()
            .find_map(|line| line.strip_prefix("home = "))
            .unwrap(),
    );
    let runtime = root.join("runtime");
    std::fs::create_dir(&runtime).unwrap();
    for name in [
        "python.exe",
        "python3.dll",
        "python312.dll",
        "vcruntime140.dll",
        "vcruntime140_1.dll",
    ] {
        std::fs::copy(base.join(name), runtime.join(name)).unwrap();
    }
    let site_packages = provider_root().join(".venv/Lib/site-packages");
    let paths = [
        base.join("Lib"),
        base.join("DLLs"),
        site_packages.clone(),
        site_packages.join("win32"),
        site_packages.join("win32/lib"),
        site_packages.join("pythonwin"),
        provider_root(),
    ];
    std::fs::write(
        runtime.join("python312._pth"),
        format!(
            "{}\nimport site\n",
            paths
                .iter()
                .map(|path| path.to_string_lossy())
                .collect::<Vec<_>>()
                .join("\n")
        ),
    )
    .unwrap();
    runtime.join("python.exe")
}

fn build_id() -> String {
    let output = Command::new(venv_python())
        .args([
            "-I",
            "-s",
            "-c",
            "from dlubal_rfem_mcp.core.identity import provider_build_id; print(provider_build_id())",
        ])
        .current_dir(provider_root())
        .output()
        .unwrap();
    assert!(output.status.success());
    String::from_utf8(output.stdout).unwrap().trim().to_string()
}

fn launch(root: &std::path::Path, port: u16) -> ProviderLaunch {
    let executable = test_python(root).canonicalize().unwrap();
    let mut probe = Command::new(&executable);
    probe.args(["-I", "-s", "-c", "from dlubal_rfem_mcp.managed_bootstrap import verify_runtime; verify_runtime(); from dlubal_rfem_mcp.core.server import create_asgi_app; print('ready')"])
        .current_dir(provider_root()).env_clear();
    for name in [
        "SystemRoot",
        "WINDIR",
        "TEMP",
        "TMP",
        "USERPROFILE",
        "APPDATA",
        "LOCALAPPDATA",
    ] {
        if let Some(value) = std::env::var_os(name) {
            probe.env(name, value);
        }
    }
    let observation = probe.output().unwrap();
    assert!(
        observation.status.success(),
        "minimal runtime failed: {}",
        String::from_utf8_lossy(&observation.stderr)
    );
    ProviderLaunch {
        executable,
        working_directory: provider_root().canonicalize().unwrap(),
        module: "dlubal_rfem_mcp.managed_bootstrap".into(),
        connector_instance_id: format!("ci_{}", "e".repeat(32)),
        generation: 1,
        port,
        bearer_token: "generation-bearer-token-0123456789abcdef".into(),
        credential_revision: 1,
        execution_database: root.join("execution.sqlite3"),
        software_identity: format!("si_{}", "f".repeat(32)),
        software_build: "6.14.0013.249".into(),
        provider_build_id: build_id(),
    }
}

#[tokio::test]
async fn real_provider_bootstrap_is_idempotent_and_stops_owned_process() {
    let root = tempfile::tempdir().unwrap();
    let reservation = std::net::TcpListener::bind("127.0.0.1:0").unwrap();
    let port = reservation.local_addr().unwrap().port();
    drop(reservation);
    let lifecycle = Arc::new(ProviderLifecycle::default());
    let launch = launch(root.path(), port);
    let secret = SecretValue::new(b"manual-test-key-no-rfem-call".to_vec()).unwrap();
    let first = lifecycle.start(launch.clone(), &secret).await.unwrap();
    let second = lifecycle.start(launch.clone(), &secret).await.unwrap();
    assert_eq!(first, second);
    assert_eq!(first.port, port);
    assert!(lifecycle
        .is_running(&launch.connector_instance_id)
        .await
        .unwrap());
    lifecycle.stop(&launch.connector_instance_id).await.unwrap();
    assert!(!lifecycle
        .is_running(&launch.connector_instance_id)
        .await
        .unwrap());
    lifecycle.stop(&launch.connector_instance_id).await.unwrap();
}

#[tokio::test]
async fn launch_contract_rejects_arbitrary_module_before_spawn() {
    let root = tempfile::tempdir().unwrap();
    let lifecycle = ProviderLifecycle::default();
    let mut launch = launch(root.path(), 8765);
    launch.module = "arbitrary.module".into();
    let secret = SecretValue::new(b"manual-test-key-no-rfem-call".to_vec()).unwrap();
    assert_eq!(
        lifecycle.start(launch, &secret).await.unwrap_err(),
        PluginError::InvalidContract
    );
}
