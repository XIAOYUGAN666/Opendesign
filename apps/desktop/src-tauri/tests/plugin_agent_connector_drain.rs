use desktop_core::plugins::host::agent_connection::AgentPluginClient;
use std::{
    io::{Read, Write},
    net::TcpListener,
    thread,
    time::Duration,
};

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
