use std::{
    io::{Read, Write},
    net::TcpListener,
    thread,
};

use desktop_core::plugins::host::{agent_connection::AgentPluginClient, types::PluginError};

#[tokio::test]
async fn snapshot_uses_only_fixed_loopback_route_and_runtime_bearer() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    let token = "runtime-token-0123456789abcdef0123456789";
    let server = thread::spawn(move || {
        let (mut stream, _) = listener.accept().unwrap();
        let mut request = vec![0_u8; 65536];
        let length = stream.read(&mut request).unwrap();
        let request = String::from_utf8_lossy(&request[..length]);
        assert!(request.starts_with("PUT /plugin-runtime/host-snapshot HTTP/1.1"));
        assert!(request
            .to_ascii_lowercase()
            .contains(&format!("authorization: bearer {token}").to_ascii_lowercase()));
        assert!(request.contains("\"leaseTtlSeconds\":30"));
        let body = b"{\"schemaVersion\":1,\"hostGeneration\":\"123e4567-e89b-12d3-a456-426614174000\",\"revision\":1,\"leaseActive\":true,\"connectors\":[]}";
        write!(
            stream,
            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\r\n",
            body.len()
        )
        .unwrap();
        stream.write_all(body).unwrap();
    });
    let client = AgentPluginClient::new(&format!("http://127.0.0.1:{port}"), token.into()).unwrap();
    let snapshot = snapshot();
    let response = client.replace_v2(&snapshot).await.unwrap();
    assert!(response.lease_active);
    server.join().unwrap();
}

#[tokio::test]
async fn snapshot_rejects_unsafe_revision_before_network_access() {
    let client = AgentPluginClient::new(
        "http://127.0.0.1:1",
        "runtime-token-0123456789abcdef0123456789".into(),
    )
    .unwrap();
    let mut value = serde_json::to_value(snapshot()).unwrap();
    value["revision"] = serde_json::json!(9007199254740992_u64);
    let invalid = serde_json::from_value(value).unwrap();
    assert_eq!(
        client.replace_v2(&invalid).await,
        Err(PluginError::InvalidContract)
    );
}

fn snapshot() -> desktop_core::plugins::host::agent_contract_generated::HostSnapshotV2 {
    desktop_core::plugins::host::agent_contract_validation::decode_private_control(
        &serde_json::to_vec(&serde_json::json!({
            "schemaVersion":2, "hostGeneration":"123e4567-e89b-12d3-a456-426614174000",
            "revision":1, "leaseTtlSeconds":30, "connectors":[],
            "installations":[], "executionObservations":[]
        }))
        .unwrap(),
    )
    .unwrap()
}

#[test]
fn client_and_snapshot_reject_noncanonical_authority() {
    assert!(matches!(
        AgentPluginClient::new("http://localhost:2024", "a".repeat(32)),
        Err(PluginError::InvalidContract)
    ));
}

#[tokio::test]
async fn fixed_verification_submits_generated_request_and_checks_response() {
    check_fixed_verification_response_after(std::time::Duration::ZERO).await;
}

#[tokio::test]
async fn fixed_verification_waits_for_the_bounded_agent_diagnostic_without_replay() {
    // Agent allows 15 seconds for discovery plus the one read-only operation.
    // A response inside that budget must not be cut off by the generic 10s client.
    check_fixed_verification_response_after(std::time::Duration::from_secs(11)).await;
}

async fn check_fixed_verification_response_after(delay: std::time::Duration) {
    use desktop_core::plugins::host::{
        agent_contract_generated::RfemDiagnosticV2,
        agent_contract_validation::decode_private_control,
    };
    use tokio::io::{AsyncReadExt, AsyncWriteExt};
    let connector = format!("ci_{}", "a".repeat(32));
    let listener = tokio::net::TcpListener::bind("127.0.0.1:0").await.unwrap();
    let endpoint = format!("http://127.0.0.1:{}", listener.local_addr().unwrap().port());
    let expected_connector = connector.clone();
    let server = tokio::spawn(async move {
        let (mut stream, _) = listener.accept().await.unwrap();
        let mut request = vec![0; 65536];
        let length = stream.read(&mut request).await.unwrap();
        let request = String::from_utf8_lossy(&request[..length]);
        assert!(request.starts_with(&format!("POST /plugin-runtime/connectors/{expected_connector}/diagnostics/application-info HTTP/1.1")));
        assert!(request.contains("\"expectedResourceRevision\":1"));
        tokio::time::sleep(delay).await;
        let body = r#"{"schemaVersion":2,"operationId":"123e4567-e89b-12d3-a456-426614174000","generation":1,"revision":1,"secretRevision":1,"resourceRevision":1,"kind":"applicationInfo","status":"connected","failureCategory":null}"#;
        let response = format!(
            "HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: {}\r\n\r\n{}",
            body.len(),
            body
        );
        stream.write_all(response.as_bytes()).await.unwrap();
    });
    let request: RfemDiagnosticV2 = decode_private_control(br#"{"operationId":"123e4567-e89b-12d3-a456-426614174000","expectedGeneration":1,"expectedRevision":1,"expectedSecretRevision":1,"expectedResourceRevision":1,"kind":"applicationInfo"}"#).unwrap();
    let client =
        AgentPluginClient::new(&endpoint, "runtime-token-0123456789abcdef0123456789".into())
            .unwrap();
    let result = client.verify_read_only(&connector, &request).await;
    if result.is_err() {
        server.abort();
    }
    assert!(
        result.is_ok(),
        "fixed generated verification must reach its Host role handler: {result:?}"
    );
    server.await.unwrap();
}
