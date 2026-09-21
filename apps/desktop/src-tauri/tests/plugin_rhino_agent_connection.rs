use desktop_core::plugins::{
    host::{
        agent_connection::{AgentPluginClient, ConnectorDescriptor, HostSnapshot},
        types::PluginError,
    },
    rhino::{
        lifecycle::{
            AuthenticatedBridge, LifecycleAction, LifecycleAdmission, LifecyclePhase,
            RhinoLifecycle,
        },
        state::{InstallationStateV1, ReleaseIdentityV1, SoftwareStateV1},
    },
};
use semver::Version;
use std::{
    io::{Read, Write},
    net::TcpListener,
    thread,
    time::Duration,
};

fn lifecycle() -> RhinoLifecycle {
    RhinoLifecycle::new(
        Some(ReleaseIdentityV1 {
            package_id: "rhino".into(),
            version: Version::new(0, 1, 0),
            sha256: format!("sha256:{}", "a".repeat(64)),
        }),
        LifecycleAdmission {
            software: SoftwareStateV1::Compatible,
            installation: InstallationStateV1::Installed,
            agent_credential_available: true,
        },
    )
}

#[tokio::test]
async fn host_snapshot_rejects_unregistered_package_ids_before_network_access() {
    let client = AgentPluginClient::new(
        "http://127.0.0.1:1",
        "runtime-token-0123456789abcdef0123456789".into(),
    )
    .unwrap();
    let connector = format!("ci_{}", "a".repeat(32));
    let build = format!("sha256:{}", "b".repeat(64));
    let catalog = format!("sha256:{}", "c".repeat(64));
    let software = format!("si_{}", "d".repeat(32));
    let snapshot = HostSnapshot {
        schema_version: 1,
        host_generation: "123e4567-e89b-12d3-a456-426614174000",
        revision: 1,
        lease_ttl_seconds: 30,
        connectors: vec![ConnectorDescriptor {
            connector_instance_id: &connector,
            package_id: "not-registered",
            plugin_version: "0.1.0",
            artifact_variant_id: "windows-x86_64-test",
            provider_build_id: &build,
            generation: 1,
            url: "http://127.0.0.1:8765/mcp".into(),
            bearer_token: "provider-token-0123456789abcdef0123456789",
            tool_catalog_digest: &catalog,
            software_identity: &software,
        }],
    };

    assert_eq!(
        client.replace(&snapshot).await.unwrap_err(),
        PluginError::InvalidContract
    );
}

#[tokio::test]
async fn connector_drain_closes_admission_and_waits_until_in_flight_calls_finish() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    let server = thread::spawn(move || {
        for in_flight in [2, 0] {
            let (mut stream, _) = listener.accept().unwrap();
            let mut request = vec![0_u8; 8192];
            let length = stream.read(&mut request).unwrap();
            let request = String::from_utf8_lossy(&request[..length]);
            assert!(request.starts_with(
                "POST /plugin-runtime/connectors/ci_aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa/drain HTTP/1.1"
            ));
            assert!(request.contains("\"expectedGeneration\":7"));
            assert!(request.contains("\"expectedRevision\":9"));
            let body =
                format!("{{\"schemaVersion\":1,\"inFlight\":{in_flight},\"status\":\"draining\"}}");
            write!(
                stream,
                "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\r\n{}",
                body.len(),
                body
            )
            .unwrap();
        }
    });
    let client = AgentPluginClient::new(
        &format!("http://127.0.0.1:{port}"),
        "runtime-token-0123456789abcdef0123456789".into(),
    )
    .unwrap();

    client
        .drain_until_idle(
            &format!("ci_{}", "a".repeat(32)),
            7,
            9,
            Duration::from_secs(2),
        )
        .await
        .unwrap();
    server.join().unwrap();
}

#[test]
fn agent_restart_republishes_the_current_generation_without_restarting_provider() {
    let lifecycle = lifecycle();
    lifecycle.begin_connect().unwrap();
    lifecycle
        .authenticate_bridge(AuthenticatedBridge {
            release_digest: format!("sha256:{}", "a".repeat(64)),
            generation: 7,
            port: 54000,
            capability_digest: format!("sha256:{}", "b".repeat(64)),
        })
        .unwrap();
    lifecycle.provider_ready(7).unwrap();
    lifecycle.agent_discovered(7).unwrap();

    assert_eq!(
        lifecycle.agent_restarted().unwrap(),
        LifecycleAction::RepublishSnapshot { generation: 7 }
    );
    assert_eq!(lifecycle.phase(), LifecyclePhase::DiscoveringTools);
}
