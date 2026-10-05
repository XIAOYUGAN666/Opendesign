use std::{
    io::{Read, Write},
    net::TcpListener,
    thread,
};

use desktop_core::plugins::host::{
    agent_connection::{AgentPluginClient, ConnectorDescriptor, HostSnapshot},
    types::PluginError,
};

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
    let client = AgentPluginClient::new(&format!("http://127.0.0.1:{port}"), token.into())
        .unwrap()
        .with_registered_packages(["dlubal-rfem"]);
    let connector = format!("ci_{}", "a".repeat(32));
    let software = format!("si_{}", "b".repeat(32));
    let build = format!("sha256:{}", "c".repeat(64));
    let catalog = format!("sha256:{}", "d".repeat(64));
    let snapshot = HostSnapshot {
        schema_version: 1,
        host_generation: "123e4567-e89b-12d3-a456-426614174000",
        revision: 1,
        lease_ttl_seconds: 30,
        connectors: vec![ConnectorDescriptor {
            connector_instance_id: &connector,
            package_id: "dlubal-rfem",
            plugin_version: "0.1.0",
            artifact_variant_id: "windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13",
            provider_build_id: &build,
            generation: 1,
            url: "http://127.0.0.1:8765/mcp".into(),
            bearer_token: "provider-token-0123456789abcdef0123456789",
            tool_catalog_digest: &catalog,
            software_identity: &software,
        }],
    };
    let response = client.replace(&snapshot).await.unwrap();
    assert!(response.lease_active);
    server.join().unwrap();
}

#[tokio::test]
async fn a_new_host_client_rejects_every_package_until_the_owner_registers_it() {
    let client = AgentPluginClient::new(
        "http://127.0.0.1:1",
        "runtime-token-0123456789abcdef0123456789".into(),
    )
    .unwrap();
    let connector = format!("ci_{}", "a".repeat(32));
    let software = format!("si_{}", "b".repeat(32));
    let provider_build = format!("sha256:{}", "c".repeat(64));
    let tool_catalog = format!("sha256:{}", "d".repeat(64));
    let snapshot = HostSnapshot {
        schema_version: 1,
        host_generation: "123e4567-e89b-12d3-a456-426614174000",
        revision: 1,
        lease_ttl_seconds: 30,
        connectors: vec![ConnectorDescriptor {
            connector_instance_id: &connector,
            package_id: "dlubal-rfem",
            plugin_version: "0.1.0",
            artifact_variant_id: "windows-x86_64-rfem-6.14.0013.249-dlubal-api-2.14.13",
            provider_build_id: &provider_build,
            generation: 1,
            url: "http://127.0.0.1:8765/mcp".into(),
            bearer_token: "provider-token-0123456789abcdef0123456789",
            tool_catalog_digest: &tool_catalog,
            software_identity: &software,
        }],
    };

    assert_eq!(
        client.replace(&snapshot).await,
        Err(PluginError::InvalidContract)
    );
}

#[test]
fn client_and_snapshot_reject_noncanonical_authority() {
    assert!(matches!(
        AgentPluginClient::new("http://localhost:2024", "a".repeat(32)),
        Err(PluginError::InvalidContract)
    ));
}
