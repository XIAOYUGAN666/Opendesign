use std::{
    sync::{Arc, Mutex},
    time::Duration,
};
use tokio::io::{AsyncBufReadExt, AsyncWriteExt, BufReader};
use uuid::Uuid;

use super::connector_control::{ConnectionBindingV1, ConnectionCauseV1, ConnectorControlCommandV1};
use super::connector_events::ConnectorEventDispatcher;
use super::connector_transport::{write_bootstrap_frame, ConnectorTransport};

fn binding() -> ConnectionBindingV1 {
    ConnectionBindingV1 {
        package_id: "fixture".into(),
        release_digest: format!("sha256:{}", "a".repeat(64)),
        connector_instance_id: format!("ci_{}", "b".repeat(32)),
        generation: 1,
        configuration_revision: 1,
        secret_revision: 0,
    }
}

#[tokio::test]
async fn startup_frame_keeps_the_pipe_open_for_later_control() {
    let (mut host, peer) = tokio::io::duplex(4096);
    let value = serde_json::json!({"schemaVersion":3,"binding":binding(),"mode":"runtime","bind":{"host":"127.0.0.1","port":12345,"path":"/mcp"},"bearerToken":"a".repeat(40),"connectorBuildId":format!("sha256:{}","c".repeat(64)),"configuration":{},"secrets":[],"dataDirectory":null,"nativePeer":null});
    write_bootstrap_frame(&mut host, &serde_json::to_vec(&value).unwrap())
        .await
        .unwrap();
    host.write_all(b"next\n").await.unwrap();
    let mut peer = BufReader::new(peer);
    let mut line = String::new();
    peer.read_line(&mut line).await.unwrap();
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&line).unwrap()["schemaVersion"],
        3
    );
    line.clear();
    peer.read_line(&mut line).await.unwrap();
    assert_eq!(line, "next\n");
}

#[tokio::test]
async fn request_registers_before_send_and_waits_for_its_own_completion() {
    let (host, peer) = tokio::io::duplex(4096);
    let events = Arc::new(Mutex::new(ConnectorEventDispatcher::new(binding())));
    let transport = ConnectorTransport::new(host, events.clone());
    let id = Uuid::new_v4();
    let command = ConnectorControlCommandV1::EnsureSoftwareConnection {
        schema_version: 1,
        operation_id: id,
        cause: ConnectionCauseV1::Manual,
        binding: binding(),
        deadline_ms: 15000,
    };
    let request = tokio::spawn(async move {
        transport
            .request_connection(command, Duration::from_secs(2))
            .await
    });
    let mut reader = BufReader::new(peer);
    let mut line = String::new();
    reader.read_line(&mut line).await.unwrap();
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&line).unwrap()["operationId"],
        id.to_string()
    );
    let event = serde_json::json!({"kind":"connectionCheckCompleted","schemaVersion":1,"operationId":id,"binding":binding(),"sequence":1,"outcome":"confirmed","reason":"none","softwareInstanceId":"si_fixture"});
    assert!(events
        .lock()
        .unwrap()
        .dispatch(&serde_json::to_vec(&event).unwrap())
        .unwrap());
    assert!(request.await.unwrap().is_ok());
}

#[tokio::test]
async fn timeout_sends_cancel_and_late_completion_cannot_update_the_waiter() {
    let (host, peer) = tokio::io::duplex(4096);
    let events = Arc::new(Mutex::new(ConnectorEventDispatcher::new(binding())));
    let transport = ConnectorTransport::new(host, events.clone());
    let id = Uuid::new_v4();
    let command = ConnectorControlCommandV1::EnsureSoftwareConnection {
        schema_version: 1,
        operation_id: id,
        cause: ConnectionCauseV1::Manual,
        binding: binding(),
        deadline_ms: 15000,
    };
    let request = tokio::spawn(async move {
        transport
            .request_connection(command, Duration::from_millis(30))
            .await
    });
    let mut reader = BufReader::new(peer);
    let mut line = String::new();
    reader.read_line(&mut line).await.unwrap();
    line.clear();
    reader.read_line(&mut line).await.unwrap();
    assert_eq!(
        serde_json::from_str::<serde_json::Value>(&line).unwrap()["kind"],
        "cancelConnectionCheck"
    );
    assert!(request.await.unwrap().is_err());
    let event = serde_json::json!({"kind":"connectionCheckCompleted","schemaVersion":1,"operationId":id,"binding":binding(),"sequence":1,"outcome":"confirmed","reason":"none","softwareInstanceId":"si_fixture"});
    assert!(!events
        .lock()
        .unwrap()
        .dispatch(&serde_json::to_vec(&event).unwrap())
        .unwrap());
}

#[tokio::test]
async fn timed_out_partial_write_cannot_be_followed_by_another_frame() {
    let (host, _peer) = tokio::io::duplex(1);
    let events = Arc::new(Mutex::new(ConnectorEventDispatcher::new(binding())));
    let transport = ConnectorTransport::new(host, events);
    let command = ConnectorControlCommandV1::EnsureSoftwareConnection {
        schema_version: 1,
        operation_id: Uuid::new_v4(),
        cause: ConnectionCauseV1::Manual,
        binding: binding(),
        deadline_ms: 15000,
    };
    assert!(transport
        .request_connection(command.clone(), Duration::from_millis(30))
        .await
        .is_err());
    assert!(
        tokio::time::timeout(Duration::from_millis(100), transport.send_control(&command))
            .await
            .unwrap()
            .is_err()
    );
}
