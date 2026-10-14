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

fn fixture_python(root: &std::path::Path) -> PathBuf {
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
    let package = root.join("dlubal_rfem_mcp");
    std::fs::create_dir(&package).unwrap();
    std::fs::write(package.join("__init__.py"), "").unwrap();
    std::fs::write(
        package.join("managed_bootstrap.py"),
        r#"
import json, sys, time
launch = json.load(sys.stdin)
print(json.dumps({"schemaVersion": 1, "kind": "ready",
    "connectorInstanceId": launch["connectorInstanceId"],
    "generation": launch["generation"], "providerBuildId": launch["providerBuildId"],
    "port": launch["bind"]["port"]}), flush=True)
time.sleep(60)
"#,
    )
    .unwrap();
    let paths = [base.join("Lib"), base.join("DLLs"), root.to_path_buf()];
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

fn fixture_launch(root: &std::path::Path, port: u16) -> ProviderLaunch {
    let executable = fixture_python(root).canonicalize().unwrap();
    ProviderLaunch {
        executable,
        working_directory: root.canonicalize().unwrap(),
        module: "dlubal_rfem_mcp.managed_bootstrap".into(),
        connector_instance_id: format!("ci_{}", "e".repeat(32)),
        generation: 1,
        port,
        bearer_token: "generation-bearer-token-0123456789abcdef".into(),
        credential_revision: 1,
        execution_database: root.join("execution.sqlite3"),
        software_identity: format!("si_{}", "f".repeat(32)),
        software_build: "6.14.0013.249".into(),
        provider_build_id: format!("sha256:{}", "a".repeat(64)),
    }
}

#[tokio::test]
async fn matching_transport_reconnect_rejects_different_resource_generation() {
    let root = tempfile::tempdir().unwrap();
    let lifecycle = ProviderLifecycle::default();
    let first = fixture_launch(root.path(), 8765);
    let secret = SecretValue::new(b"fixture-key".to_vec()).unwrap();
    lifecycle.start(first.clone(), &secret).await.unwrap();
    let mut replacement = first.clone();
    replacement.generation += 1;
    let result = lifecycle.start(replacement, &secret).await;
    lifecycle.stop(&first.connector_instance_id).await.unwrap();
    assert_eq!(result.unwrap_err(), PluginError::PluginBusy);
}

#[tokio::test]
async fn ready_read_ahead_and_each_following_frame_are_preserved_and_bounded() {
    use desktop_core::plugins::host::runtime::read_bounded_frame;
    let frame = vec![b'x'; 12 * 1024];
    let mut input = b"ready\n".to_vec();
    for _ in 0..4 {
        input.extend_from_slice(&frame);
        input.push(b'\n');
    }
    let mut reader = tokio::io::BufReader::new(input.as_slice());
    assert_eq!(
        read_bounded_frame(&mut reader, 64 * 1024).await.unwrap(),
        b"ready\n"
    );
    for _ in 0..4 {
        assert_eq!(
            read_bounded_frame(&mut reader, 16 * 1024)
                .await
                .unwrap()
                .len(),
            frame.len() + 1
        );
    }
    assert!(read_bounded_frame(&mut reader, 16 * 1024).await.is_err());
    let oversize = vec![b'x'; 16 * 1024 + 1];
    assert!(read_bounded_frame(
        &mut tokio::io::BufReader::new(oversize.as_slice()),
        16 * 1024
    )
    .await
    .is_err());
}

#[test]
fn status_generation_sequence_eof_and_stale_never_invent_idle() {
    use desktop_core::plugins::host::runtime::{
        ExecutionState, ProviderExecutionViewV1, StatusObservation,
    };
    use std::time::Duration;
    let mut status = StatusObservation::new(7);
    assert_eq!(
        status.view(Duration::from_secs(5)).state,
        ExecutionState::Unknown
    );
    status
        .accept(ProviderExecutionViewV1 {
            generation: 7,
            sequence: 1,
            state: ExecutionState::Idle,
        })
        .unwrap();
    assert_eq!(
        status.view(Duration::from_secs(5)).state,
        ExecutionState::Idle
    );
    assert_eq!(
        status.view(Duration::ZERO).state,
        ExecutionState::Unverifiable
    );
    assert!(status
        .accept(ProviderExecutionViewV1 {
            generation: 7,
            sequence: 3,
            state: ExecutionState::Idle
        })
        .is_err());
    assert_eq!(
        status.view(Duration::from_secs(5)).state,
        ExecutionState::Unverifiable
    );
    for (generation, sequence) in [(8, 1), (7, 0)] {
        let mut status = StatusObservation::new(7);
        assert!(status
            .accept(ProviderExecutionViewV1 {
                generation,
                sequence,
                state: ExecutionState::Idle
            })
            .is_err());
        assert_eq!(
            status.view(Duration::from_secs(5)).state,
            ExecutionState::Unverifiable
        );
    }
}

#[tokio::test]
async fn missing_owner_decoder_and_eof_are_unverifiable() {
    use desktop_core::plugins::host::runtime::{
        consume_provider_status, ExecutionState, StatusObservation,
    };
    use std::sync::Mutex;
    let status = Arc::new(Mutex::new(StatusObservation::new(1)));
    consume_provider_status(
        tokio::io::BufReader::new(b"opaque-owner-frame\n".as_slice()),
        status.clone(),
        None,
    )
    .await;
    assert_eq!(
        status
            .lock()
            .unwrap()
            .view(std::time::Duration::from_secs(5))
            .state,
        ExecutionState::Unverifiable
    );
}

#[test]
fn recovery_is_bounded_and_never_replays_action() {
    use desktop_core::plugins::host::runtime::{transport_probe_delay, RecoveryBudget};
    use std::time::Duration;
    let mut budget = RecoveryBudget::default();
    for (attempt, seconds) in [1, 2, 4, 8, 30].into_iter().enumerate() {
        assert_eq!(
            budget.crash_delay(Duration::from_secs(attempt as u64), 0),
            Some(Duration::from_secs(seconds))
        );
    }
    assert_eq!(budget.crash_delay(Duration::from_secs(5), 0), None);
    assert_eq!(
        budget.crash_delay(Duration::from_secs(600), -200),
        Some(Duration::from_millis(24_000))
    );
    assert_eq!(transport_probe_delay(0, -200), Duration::from_secs(4));
    assert_eq!(transport_probe_delay(99, 200), Duration::from_secs(36));
}

#[tokio::test]
async fn signed_owner_decoder_consumes_many_bounded_frames_then_eof_invalidates_idle() {
    use desktop_core::plugins::host::runtime::{
        consume_provider_status, ExecutionState, ProviderExecutionViewV1, ProviderStatusDecoder,
        StatusObservation,
    };
    use std::sync::{
        atomic::{AtomicUsize, Ordering},
        Mutex,
    };
    struct FixtureDecoder(Arc<AtomicUsize>);
    impl ProviderStatusDecoder for FixtureDecoder {
        fn decode(&self, frame: &[u8]) -> Result<ProviderExecutionViewV1, PluginError> {
            self.0.fetch_add(1, Ordering::SeqCst);
            let sequence = std::str::from_utf8(frame)
                .unwrap()
                .split(':')
                .next()
                .unwrap()
                .parse()
                .unwrap();
            Ok(ProviderExecutionViewV1 {
                generation: 1,
                sequence,
                state: ExecutionState::Idle,
            })
        }
    }
    // Fixture format is intentionally not a production lifecycle schema.
    let mut input = String::new();
    for sequence in 1..=20 {
        input.push_str(&format!("{sequence}:{}\n", "x".repeat(2048)));
    }
    let status = Arc::new(Mutex::new(StatusObservation::new(1)));
    let calls = Arc::new(AtomicUsize::new(0));
    consume_provider_status(
        tokio::io::BufReader::new(input.as_bytes()),
        status.clone(),
        Some(Arc::new(FixtureDecoder(calls.clone()))),
    )
    .await;
    assert_eq!(calls.load(Ordering::SeqCst), 20);
    let view = status
        .lock()
        .unwrap()
        .view(std::time::Duration::from_secs(5));
    assert_eq!(view.sequence, 20);
    assert_eq!(view.state, ExecutionState::Unverifiable);
}

#[tokio::test]
async fn cancelling_status_reader_invalidates_previous_idle() {
    use desktop_core::plugins::host::runtime::{
        consume_provider_status, ExecutionState, ProviderExecutionViewV1, ProviderStatusDecoder,
        StatusObservation,
    };
    use std::{sync::Mutex, time::Duration};
    use tokio::io::AsyncWriteExt;
    struct FixtureDecoder;
    impl ProviderStatusDecoder for FixtureDecoder {
        fn decode(&self, _: &[u8]) -> Result<ProviderExecutionViewV1, PluginError> {
            Ok(ProviderExecutionViewV1 {
                generation: 1,
                sequence: 1,
                state: ExecutionState::Idle,
            })
        }
    }
    let (mut writer, reader) = tokio::io::duplex(64);
    let state = Arc::new(Mutex::new(StatusObservation::new(1)));
    let task = tokio::spawn(consume_provider_status(
        tokio::io::BufReader::new(reader),
        state.clone(),
        Some(Arc::new(FixtureDecoder)),
    ));
    writer.write_all(b"fixture-frame\n").await.unwrap();
    tokio::time::timeout(Duration::from_secs(1), async {
        loop {
            if state.lock().unwrap().view(Duration::from_secs(5)).state == ExecutionState::Idle {
                break;
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    task.abort();
    assert!(task.await.unwrap_err().is_cancelled());
    assert_eq!(
        state.lock().unwrap().view(Duration::from_secs(5)).state,
        ExecutionState::Unverifiable
    );
}
