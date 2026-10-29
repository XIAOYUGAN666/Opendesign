use std::sync::{Arc, Mutex};
use tokio::io::{AsyncBufReadExt, BufReader};

use super::connection_coordinator::ConnectionCoordinator;
use super::connector_control::{
    ConnectionBindingV1, ConnectionCauseV1, ConnectorBootstrapNativePeerV3, PrivateText,
};
use super::connector_events::ConnectorEventDispatcher;
use super::connector_transport::ConnectorTransport;
use super::types::SoftwareConnectionStateV1;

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
async fn scheduler_starts_a_connection_without_a_page_or_agent() {
    let (host, peer) = tokio::io::duplex(4096);
    let events = Arc::new(Mutex::new(ConnectorEventDispatcher::new(binding())));
    let coordinator = Arc::new(ConnectionCoordinator::new(
        binding(),
        Arc::new(ConnectorTransport::new(host, events.clone())),
    ));
    let (shutdown, receiver) = tokio::sync::watch::channel(false);
    let task = tokio::spawn(coordinator.clone().run(receiver));
    let mut reader = BufReader::new(peer);
    let mut line = String::new();
    tokio::time::timeout(
        std::time::Duration::from_secs(2),
        reader.read_line(&mut line),
    )
    .await
    .unwrap()
    .unwrap();
    let command: serde_json::Value = serde_json::from_str(&line).unwrap();
    assert_eq!(command["cause"], "startup");
    let event = serde_json::json!({"kind":"connectionCheckCompleted","schemaVersion":1,"operationId":command["operationId"],"binding":binding(),"sequence":1,"outcome":"confirmed","reason":"none","softwareInstanceId":"si_fixture"});
    events
        .lock()
        .unwrap()
        .dispatch(&serde_json::to_vec(&event).unwrap())
        .unwrap();
    tokio::time::timeout(std::time::Duration::from_secs(2), async {
        loop {
            if coordinator.view().await.state == SoftwareConnectionStateV1::Connected {
                break;
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    shutdown.send(true).unwrap();
    tokio::time::timeout(std::time::Duration::from_secs(2), task)
        .await
        .unwrap()
        .unwrap();
}

#[tokio::test]
async fn authenticated_disconnect_event_invalidates_current_software() {
    let (host, peer) = tokio::io::duplex(4096);
    let events = Arc::new(Mutex::new(ConnectorEventDispatcher::new(binding())));
    let coordinator = Arc::new(ConnectionCoordinator::new(
        binding(),
        Arc::new(ConnectorTransport::new(host, events.clone())),
    ));
    let (shutdown, receiver) = tokio::sync::watch::channel(false);
    let task = tokio::spawn(coordinator.clone().run(receiver));
    let mut reader = BufReader::new(peer);
    let mut line = String::new();
    reader.read_line(&mut line).await.unwrap();
    let command: serde_json::Value = serde_json::from_str(&line).unwrap();
    let confirmed = serde_json::json!({"kind":"connectionCheckCompleted","schemaVersion":1,"operationId":command["operationId"],"binding":binding(),"sequence":1,"outcome":"confirmed","reason":"none","softwareInstanceId":"si_fixture"});
    events
        .lock()
        .unwrap()
        .dispatch(&serde_json::to_vec(&confirmed).unwrap())
        .unwrap();
    tokio::time::timeout(std::time::Duration::from_secs(2), async {
        loop {
            if coordinator.view().await.state == SoftwareConnectionStateV1::Connected {
                break;
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    let disconnected = serde_json::json!({"kind":"softwareConnectionChanged","schemaVersion":1,"binding":binding(),"sequence":2,"outcome":"blocked","reason":"softwareNotRunning","softwareInstanceId":"si_fixture"});
    events
        .lock()
        .unwrap()
        .dispatch(&serde_json::to_vec(&disconnected).unwrap())
        .unwrap();
    tokio::time::timeout(std::time::Duration::from_secs(2), async {
        loop {
            if coordinator.view().await.state == SoftwareConnectionStateV1::Disconnected {
                break;
            }
            tokio::task::yield_now().await;
        }
    })
    .await
    .unwrap();
    assert_eq!(
        coordinator.view().await.reason,
        super::connector_control::ConnectionReasonV1::SoftwareNotRunning
    );
    shutdown.send(true).unwrap();
    task.await.unwrap();
}

#[tokio::test]
async fn manual_and_background_wait_for_the_same_operation() {
    let (host, peer) = tokio::io::duplex(4096);
    let events = Arc::new(Mutex::new(ConnectorEventDispatcher::new(binding())));
    let transport = Arc::new(ConnectorTransport::new(host, events.clone()));
    let coordinator = Arc::new(ConnectionCoordinator::new(binding(), transport));
    let first = tokio::spawn({
        let coordinator = coordinator.clone();
        async move { coordinator.check(ConnectionCauseV1::Startup).await }
    });
    let mut reader = BufReader::new(peer);
    let mut line = String::new();
    reader.read_line(&mut line).await.unwrap();
    let command: serde_json::Value = serde_json::from_str(&line).unwrap();
    let second = tokio::spawn({
        let coordinator = coordinator.clone();
        async move { coordinator.check(ConnectionCauseV1::Manual).await }
    });
    tokio::task::yield_now().await;
    let event = serde_json::json!({"kind":"connectionCheckCompleted","schemaVersion":1,"operationId":command["operationId"],"binding":binding(),"sequence":1,"outcome":"confirmed","reason":"none","softwareInstanceId":"si_fixture"});
    events
        .lock()
        .unwrap()
        .dispatch(&serde_json::to_vec(&event).unwrap())
        .unwrap();
    assert_eq!(
        first.await.unwrap().unwrap().state,
        SoftwareConnectionStateV1::Connected
    );
    assert_eq!(
        second.await.unwrap().unwrap().state,
        SoftwareConnectionStateV1::Connected
    );
    line.clear();
    assert!(tokio::time::timeout(
        std::time::Duration::from_millis(30),
        reader.read_line(&mut line)
    )
    .await
    .is_err());
}

#[tokio::test]
async fn hard_condition_does_not_retry_until_manual_request() {
    let (host, peer) = tokio::io::duplex(4096);
    let events = Arc::new(Mutex::new(ConnectorEventDispatcher::new(binding())));
    let coordinator = Arc::new(ConnectionCoordinator::new(
        binding(),
        Arc::new(ConnectorTransport::new(host, events.clone())),
    ));
    let first = tokio::spawn({
        let coordinator = coordinator.clone();
        async move { coordinator.check(ConnectionCauseV1::Startup).await }
    });
    let mut reader = BufReader::new(peer);
    let mut line = String::new();
    reader.read_line(&mut line).await.unwrap();
    let command: serde_json::Value = serde_json::from_str(&line).unwrap();
    let event = serde_json::json!({"kind":"connectionCheckCompleted","schemaVersion":1,"operationId":command["operationId"],"binding":binding(),"sequence":1,"outcome":"blocked","reason":"softwareNotRunning","softwareInstanceId":null});
    events
        .lock()
        .unwrap()
        .dispatch(&serde_json::to_vec(&event).unwrap())
        .unwrap();
    assert_eq!(
        first.await.unwrap().unwrap().state,
        SoftwareConnectionStateV1::Disconnected
    );
    assert_eq!(
        coordinator
            .check(ConnectionCauseV1::Periodic)
            .await
            .unwrap()
            .state,
        SoftwareConnectionStateV1::Disconnected
    );
    line.clear();
    assert!(tokio::time::timeout(
        std::time::Duration::from_millis(30),
        reader.read_line(&mut line)
    )
    .await
    .is_err());
    let manual = tokio::spawn({
        let coordinator = coordinator.clone();
        async move { coordinator.check(ConnectionCauseV1::Manual).await }
    });
    reader.read_line(&mut line).await.unwrap();
    let command: serde_json::Value = serde_json::from_str(&line).unwrap();
    let event = serde_json::json!({"kind":"connectionCheckCompleted","schemaVersion":1,"operationId":command["operationId"],"binding":binding(),"sequence":2,"outcome":"confirmed","reason":"none","softwareInstanceId":"si_fixture"});
    events
        .lock()
        .unwrap()
        .dispatch(&serde_json::to_vec(&event).unwrap())
        .unwrap();
    assert_eq!(
        manual.await.unwrap().unwrap().state,
        SoftwareConnectionStateV1::Connected
    );
}

#[tokio::test]
async fn reconnecting_with_the_same_authenticated_native_peer_does_not_send_duplicate_control() {
    let (host, peer_stream) = tokio::io::duplex(4096);
    let events = Arc::new(Mutex::new(ConnectorEventDispatcher::new(binding())));
    let coordinator =
        ConnectionCoordinator::new(binding(), Arc::new(ConnectorTransport::new(host, events)));
    let peer = ConnectorBootstrapNativePeerV3 {
        host: "127.0.0.1".into(),
        port: 12345,
        token: PrivateText::new("s".repeat(40)),
        generation: 1,
        connector_build_id: format!("sha256:{}", "c".repeat(64)),
        contract_digest: format!("sha256:{}", "d".repeat(64)),
        software_instance_id: "si_fixture".into(),
    };
    let mut reader = BufReader::new(peer_stream);
    coordinator
        .update_native_peer(Some(peer.clone()))
        .await
        .unwrap();
    let mut first = String::new();
    reader.read_line(&mut first).await.unwrap();
    assert!(first.contains("nativePeerChanged"));

    coordinator.update_native_peer(Some(peer)).await.unwrap();
    let mut duplicate = String::new();
    assert!(tokio::time::timeout(
        std::time::Duration::from_millis(30),
        reader.read_line(&mut duplicate)
    )
    .await
    .is_err());
}
