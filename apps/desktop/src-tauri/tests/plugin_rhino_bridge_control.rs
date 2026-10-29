use desktop_core::plugins::{
    host::types::{PluginError, ReleaseManifestV1},
    rhino::{
        bridge_control::{
            authenticate_registration, validate_admission_state, validate_bridge_ready,
            validate_process_identity, validate_registration, BridgeAdmissionState,
            BridgeControlIo, BridgeControlState, BridgeProcessEvidence, BridgeProcessExpectation,
            BridgeReleaseIdentity,
        },
        state::{InstallationStateV1, SoftwareStateV1},
    },
};
use serde_json::{json, Value};
use std::{
    io,
    path::PathBuf,
    pin::Pin,
    sync::{
        atomic::{AtomicBool, Ordering},
        Arc,
    },
    task::{Context, Poll},
};
use tokio::io::{AsyncRead, AsyncReadExt, AsyncWrite, AsyncWriteExt, DuplexStream, ReadBuf};

#[path = "fixtures/plugins/rhino_release.rs"]
mod rhino_release;

const PROVIDER_BUILD_ID: &str =
    "sha256:1111111111111111111111111111111111111111111111111111111111111111";
const CONTRACT_DIGEST: &str =
    "sha256:6666666666666666666666666666666666666666666666666666666666666666";
const CAPABILITY_DIGEST: &str =
    "sha256:7777777777777777777777777777777777777777777777777777777777777777";
const PLUGIN_ID: &str = "74a1e8f4-1134-4686-a3e5-ee8bf393dec9";

fn release_identity() -> BridgeReleaseIdentity {
    let release =
        ReleaseManifestV1::decode(&serde_json::to_vec(&rhino_release::release()).unwrap()).unwrap();
    BridgeReleaseIdentity::from_release(&release).unwrap()
}

fn registration() -> Value {
    json!({
        "schemaVersion": 1,
        "kind": "register",
        "protocol": "rhino-mcp-control-v1",
        "pluginId": PLUGIN_ID,
        "bridgeVersion": "0.1.0",
        "bridgeContractVersion": 1,
        "rhinoMajor": 8,
        "connectorBuildId": PROVIDER_BUILD_ID,
        "contractDigest": CONTRACT_DIGEST,
        "capabilityDigest": CAPABILITY_DIGEST
    })
}

fn process_expectation() -> BridgeProcessExpectation {
    BridgeProcessExpectation {
        user_sid: "S-1-5-21-111-222-333-1001".into(),
        elevated: false,
        image_path: PathBuf::from(r"C:\Program Files\Rhino 8\System\Rhino.exe"),
        exact_build: "8.17.25066.7001".into(),
        architecture: "x86_64".into(),
        executable_digest: format!("sha256:{}", "a".repeat(64)),
        supported_builds: vec!["8.17.25066.7001".into()],
    }
}

fn process_evidence() -> BridgeProcessEvidence {
    BridgeProcessEvidence {
        process_id: 4242,
        user_sid: "S-1-5-21-111-222-333-1001".into(),
        elevated: false,
        image_path: PathBuf::from(r"c:\program files\rhino 8\system\rhino.exe"),
        file_version: "8.17.25066.7001".into(),
        architecture: "x86_64".into(),
        executable_digest: format!("sha256:{}", "a".repeat(64)),
        is_alive: true,
        process_lifetime: None,
    }
}

struct TestPipe {
    stream: DuplexStream,
    process_id: u32,
    read_attempted: Arc<AtomicBool>,
}

impl BridgeControlIo for TestPipe {
    fn client_process_id(&self) -> Result<u32, PluginError> {
        Ok(self.process_id)
    }
}

impl AsyncRead for TestPipe {
    fn poll_read(
        mut self: Pin<&mut Self>,
        context: &mut Context<'_>,
        buffer: &mut ReadBuf<'_>,
    ) -> Poll<io::Result<()>> {
        self.read_attempted.store(true, Ordering::SeqCst);
        Pin::new(&mut self.stream).poll_read(context, buffer)
    }
}

impl AsyncWrite for TestPipe {
    fn poll_write(
        mut self: Pin<&mut Self>,
        context: &mut Context<'_>,
        bytes: &[u8],
    ) -> Poll<io::Result<usize>> {
        Pin::new(&mut self.stream).poll_write(context, bytes)
    }

    fn poll_flush(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        Pin::new(&mut self.stream).poll_flush(context)
    }

    fn poll_shutdown(mut self: Pin<&mut Self>, context: &mut Context<'_>) -> Poll<io::Result<()>> {
        Pin::new(&mut self.stream).poll_shutdown(context)
    }
}

fn framed(value: Value) -> Vec<u8> {
    let body = serde_json::to_vec(&value).unwrap();
    let mut frame = (body.len() as u32).to_be_bytes().to_vec();
    frame.extend_from_slice(&body);
    frame
}

#[test]
fn signed_release_supplies_the_expected_bridge_and_capability_identity() {
    let identity = release_identity();
    assert_eq!(identity.package_id, "rhino");
    assert_eq!(identity.bridge_version.to_string(), "0.1.0");
    assert_eq!(identity.plugin_id.to_string(), PLUGIN_ID);
    assert_eq!(identity.contract_version, 1);
    assert_eq!(identity.contract_digest, CONTRACT_DIGEST);
    assert_eq!(identity.capability_digest, CAPABILITY_DIGEST);
    assert_eq!(identity.connector_build_id, PROVIDER_BUILD_ID);

    let mut value = rhino_release::release();
    value["native"]
        .as_object_mut()
        .unwrap()
        .remove("capabilityDigest");
    let release = ReleaseManifestV1::decode(&serde_json::to_vec(&value).unwrap()).unwrap();
    assert!(BridgeReleaseIdentity::from_release(&release).is_err());
}

#[test]
fn bridge_registration_is_bounded_exact_and_release_bound() {
    let expected = release_identity();
    let valid = serde_json::to_vec(&registration()).unwrap();
    assert!(validate_registration(&valid, &expected).is_ok());

    let mut at_limit = valid.clone();
    at_limit.resize(64 * 1024, b' ');
    assert!(validate_registration(&at_limit, &expected).is_ok());
    at_limit.push(b' ');
    assert_eq!(
        validate_registration(&at_limit, &expected),
        Err(PluginError::AttachmentRejected)
    );

    let mut extra = registration();
    extra["pid"] = json!(4242);
    assert!(validate_registration(&serde_json::to_vec(&extra).unwrap(), &expected).is_err());

    let duplicate = br#"{"schemaVersion":1,"schemaVersion":1,"kind":"register","protocol":"rhino-mcp-control-v1","pluginId":"74a1e8f4-1134-4686-a3e5-ee8bf393dec9","bridgeVersion":"0.1.0","bridgeContractVersion":1,"rhinoMajor":8,"connectorBuildId":"sha256:1111111111111111111111111111111111111111111111111111111111111111","contractDigest":"sha256:6666666666666666666666666666666666666666666666666666666666666666","capabilityDigest":"sha256:7777777777777777777777777777777777777777777777777777777777777777"}"#;
    assert!(validate_registration(duplicate, &expected).is_err());
}

#[tokio::test]
async fn process_identity_is_verified_before_any_registration_bytes_are_read() {
    let (server, _client) = tokio::io::duplex(64 * 1024);
    let read_attempted = Arc::new(AtomicBool::new(false));
    let pipe = TestPipe {
        stream: server,
        process_id: 4242,
        read_attempted: Arc::clone(&read_attempted),
    };
    let mut wrong_peer = process_evidence();
    wrong_peer.user_sid = "S-1-5-21-999-999-999-1002".into();
    let state = BridgeControlState::default();

    let result = authenticate_registration(
        pipe,
        &process_expectation(),
        &release_identity(),
        BridgeAdmissionState {
            software: SoftwareStateV1::Compatible,
            installation: InstallationStateV1::Installed,
        },
        9,
        &state,
        |_| Ok(wrong_peer),
    )
    .await;

    assert_eq!(result.err(), Some(PluginError::AttachmentRejected));
    assert!(!read_attempted.load(Ordering::SeqCst));
    assert!(state.claim(10).is_ok());
}

#[tokio::test]
async fn cancelling_a_blocked_registration_releases_the_single_bridge_slot() {
    let (server, _client) = tokio::io::duplex(64 * 1024);
    let pipe = TestPipe {
        stream: server,
        process_id: 4242,
        read_attempted: Arc::new(AtomicBool::new(false)),
    };
    let state = BridgeControlState::default();

    let result = tokio::time::timeout(
        std::time::Duration::from_millis(20),
        authenticate_registration(
            pipe,
            &process_expectation(),
            &release_identity(),
            BridgeAdmissionState {
                software: SoftwareStateV1::Compatible,
                installation: InstallationStateV1::Installed,
            },
            9,
            &state,
            |_| Ok(process_evidence()),
        ),
    )
    .await;

    assert!(
        result.is_err(),
        "the registration waits for a complete frame"
    );
    assert!(
        state.claim(10).is_ok(),
        "cancellation releases the generation slot"
    );
}

#[tokio::test]
async fn authenticated_registration_emits_a_distinct_bridge_lease_and_accepts_ready() {
    let (server, mut client) = tokio::io::duplex(64 * 1024);
    let read_attempted = Arc::new(AtomicBool::new(false));
    let pipe = TestPipe {
        stream: server,
        process_id: 4242,
        read_attempted,
    };
    client.write_all(&framed(registration())).await.unwrap();
    client
        .write_all(&framed(json!({
            "schemaVersion": 2,
            "kind": "bridgeReady",
            "previousSessionState": "quiescent",
            "generation": 9,
            "port": 45823,
            "capabilityDigest": CAPABILITY_DIGEST
        })))
        .await
        .unwrap();
    let state = BridgeControlState::default();
    let session = authenticate_registration(
        pipe,
        &process_expectation(),
        &release_identity(),
        BridgeAdmissionState {
            software: SoftwareStateV1::Compatible,
            installation: InstallationStateV1::Installed,
        },
        9,
        &state,
        |_| Ok(process_evidence()),
    )
    .await
    .unwrap();

    assert_eq!(session.generation(), 9);
    assert_eq!(session.port(), 45823);
    assert_eq!(session.capability_digest(), CAPABILITY_DIGEST);
    assert_ne!(session.bridge_token(), session.connector_token());
    let lease = read_frame_from(&mut client).await;
    assert_eq!(lease["kind"], "lease");
    assert_eq!(lease["generation"], 9);
    assert_eq!(lease["token"], session.bridge_token());
    assert!(!lease.to_string().contains(session.connector_token()));
    assert_eq!(state.claim(10).err(), Some(PluginError::AttachmentRejected));
    drop(session);
    assert!(state.claim(10).is_ok());
}

#[tokio::test]
async fn idle_authenticated_control_session_outlives_the_handshake_frame_deadline() {
    let (server, mut client) = tokio::io::duplex(64 * 1024);
    let pipe = TestPipe {
        stream: server,
        process_id: 4242,
        read_attempted: Arc::new(AtomicBool::new(false)),
    };
    client.write_all(&framed(registration())).await.unwrap();
    client
        .write_all(&framed(json!({
            "schemaVersion": 2,
            "kind": "bridgeReady",
            "previousSessionState": "quiescent",
            "generation": 10,
            "port": 45823,
            "capabilityDigest": CAPABILITY_DIGEST
        })))
        .await
        .unwrap();
    let session = authenticate_registration(
        pipe,
        &process_expectation(),
        &release_identity(),
        BridgeAdmissionState {
            software: SoftwareStateV1::Compatible,
            installation: InstallationStateV1::Installed,
        },
        10,
        &BridgeControlState::default(),
        |_| Ok(process_evidence()),
    )
    .await
    .unwrap();
    let monitor = tokio::spawn(async move {
        let mut session = session;
        session.wait_for_disconnect().await
    });

    tokio::time::sleep(std::time::Duration::from_secs(6)).await;
    assert!(
        !monitor.is_finished(),
        "idle session must not expire as a frame"
    );
    drop(client);
    assert_eq!(monitor.await.unwrap(), Ok(()));
}

async fn read_frame_from(stream: &mut DuplexStream) -> Value {
    let mut length = [0; 4];
    stream.read_exact(&mut length).await.unwrap();
    let length = u32::from_be_bytes(length) as usize;
    let mut bytes = vec![0; length];
    stream.read_exact(&mut bytes).await.unwrap();
    serde_json::from_slice(&bytes).unwrap()
}

#[test]
fn registration_rejects_wrong_protocol_guid_version_contract_and_capabilities() {
    let expected = release_identity();
    for (field, value) in [
        ("schemaVersion", json!(2)),
        ("kind", json!("other")),
        ("protocol", json!("another-pipe")),
        ("pluginId", json!("00000000-0000-0000-0000-000000000001")),
        ("bridgeVersion", json!("0.0.9")),
        ("bridgeContractVersion", json!(2)),
        ("rhinoMajor", json!(9)),
        (
            "capabilityDigest",
            json!("sha256:8888888888888888888888888888888888888888888888888888888888888888"),
        ),
    ] {
        let mut changed = registration();
        changed[field] = value;
        assert!(
            validate_registration(&serde_json::to_vec(&changed).unwrap(), &expected).is_err(),
            "registration.{field}"
        );
    }
}

#[test]
fn bridge_ready_requires_current_generation_port_and_signed_capability() {
    let valid = json!({
        "schemaVersion": 2,
        "kind": "bridgeReady",
        "previousSessionState": "quiescent",
        "generation": 9,
        "port": 45823,
        "capabilityDigest": CAPABILITY_DIGEST
    });
    assert!(
        validate_bridge_ready(&serde_json::to_vec(&valid).unwrap(), 9, CAPABILITY_DIGEST).is_ok()
    );

    for (field, value) in [
        ("schemaVersion", json!(1)),
        ("kind", json!("ready")),
        ("generation", json!(8)),
        ("port", json!(0)),
        ("port", json!(65536)),
        (
            "capabilityDigest",
            json!("sha256:8888888888888888888888888888888888888888888888888888888888888888"),
        ),
    ] {
        let mut changed = valid.clone();
        changed[field] = value;
        assert!(validate_bridge_ready(
            &serde_json::to_vec(&changed).unwrap(),
            9,
            CAPABILITY_DIGEST
        )
        .is_err());
    }
}

#[test]
fn process_identity_requires_the_live_same_user_rhino_image_and_supported_build() {
    let expected = process_expectation();
    assert!(validate_process_identity(4242, &expected, &process_evidence()).is_ok());

    let mut wrong = process_evidence();
    wrong.process_id = 7;
    assert!(validate_process_identity(4242, &expected, &wrong).is_err());

    let mut wrong = process_evidence();
    wrong.user_sid = "S-1-5-21-999-999-999-1002".into();
    assert!(validate_process_identity(4242, &expected, &wrong).is_err());

    let mut wrong = process_evidence();
    wrong.elevated = true;
    assert!(validate_process_identity(4242, &expected, &wrong).is_err());

    for mutate in [
        |value: &mut BridgeProcessEvidence| {
            value.image_path = PathBuf::from(r"C:\renamed\Rhino.exe")
        },
        |value: &mut BridgeProcessEvidence| value.file_version = "9.0.0.1".into(),
        |value: &mut BridgeProcessEvidence| value.architecture = "unsupported".into(),
        |value: &mut BridgeProcessEvidence| {
            value.executable_digest = format!("sha256:{}", "b".repeat(64))
        },
        |value: &mut BridgeProcessEvidence| value.is_alive = false,
    ] {
        let mut wrong = process_evidence();
        mutate(&mut wrong);
        assert!(validate_process_identity(4242, &expected, &wrong).is_err());
    }

    let mut unsupported = expected;
    unsupported.supported_builds = vec!["8.18.0.0".into()];
    assert!(validate_process_identity(4242, &unsupported, &process_evidence()).is_err());
}

#[test]
fn admission_requires_detected_rhino_and_a_committed_or_activation_pending_release() {
    let supported = BridgeAdmissionState {
        software: SoftwareStateV1::Compatible,
        installation: InstallationStateV1::ActivationPending,
    };
    assert!(validate_admission_state(supported).is_ok());

    for unsupported in [
        BridgeAdmissionState {
            software: SoftwareStateV1::NotDetected,
            installation: InstallationStateV1::Installed,
        },
        BridgeAdmissionState {
            software: SoftwareStateV1::Unsupported,
            installation: InstallationStateV1::ActivationPending,
        },
        BridgeAdmissionState {
            software: SoftwareStateV1::Compatible,
            installation: InstallationStateV1::NotInstalled,
        },
        BridgeAdmissionState {
            software: SoftwareStateV1::Compatible,
            installation: InstallationStateV1::RepairRequired,
        },
    ] {
        assert_eq!(
            validate_admission_state(unsupported),
            Err(PluginError::AttachmentRejected)
        );
    }
}

#[test]
fn only_one_bridge_lease_can_own_a_generation_and_drop_releases_the_slot() {
    let state = BridgeControlState::default();
    let active = state.claim(9).unwrap();
    assert_eq!(state.claim(9).err(), Some(PluginError::AttachmentRejected));
    assert_eq!(state.claim(10).err(), Some(PluginError::AttachmentRejected));
    drop(active);
    assert!(state.claim(10).is_ok());
}

#[test]
fn invalid_or_sensitive_peer_values_never_appear_in_public_errors() {
    let path = r"C:\Users\private\Rhino.exe";
    let mut evidence = process_evidence();
    evidence.image_path = PathBuf::from(path);
    let error = validate_process_identity(4242, &process_expectation(), &evidence).unwrap_err();
    let message = error.to_string();
    assert!(!message.contains(path));
    assert!(!message.contains("4242"));
    assert!(!message.contains("S-1-5-21"));
    assert!(!message.contains("token"));
}
