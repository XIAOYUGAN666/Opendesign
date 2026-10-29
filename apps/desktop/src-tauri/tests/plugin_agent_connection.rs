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
