use super::*;
use std::{sync::Arc, time::Duration};
use tokio::{
    io::{AsyncReadExt, AsyncWriteExt},
    net::{TcpListener, TcpStream},
    sync::oneshot,
};

fn setup(port: u16) -> (Arc<AgentHttpTransport>, AgentServerConnection) {
    let transport = Arc::new(AgentHttpTransport::default());
    let connection = AgentServerConnection::loopback(port);
    transport.update_connection(&AgentServerLifecycleSnapshot::Ready {
        connection: connection.clone(),
    });
    (transport, connection)
}

fn input(connection: &AgentServerConnection, path: &str) -> AgentHttpCreateInput {
    AgentHttpCreateInput {
        expected_origin: connection.agent_server_url.clone(),
        expected_ui_access_token: connection.ui_access_token.secret().to_string(),
        method: "GET".into(),
        path_and_query: path.into(),
        headers: vec![],
        body_base64: None,
    }
}

async fn accept_request(listener: &TcpListener) -> (TcpStream, String) {
    let (mut stream, _) = listener.accept().await.unwrap();
    let mut bytes = Vec::new();
    loop {
        let mut byte = [0];
        stream.read_exact(&mut byte).await.unwrap();
        bytes.push(byte[0]);
        if bytes.ends_with(b"\r\n\r\n") {
            break;
        }
    }
    (stream, String::from_utf8(bytes).unwrap())
}

#[tokio::test]
async fn binary_stream_has_bounded_short_reads_and_eof() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let (transport, connection) = setup(listener.local_addr().unwrap().port());
    let body: Vec<u8> = (0..150_003).map(|index| (index % 256) as u8).collect();
    let expected = body.clone();
    let server = tokio::spawn(async move {
        let (mut stream, request) = accept_request(&listener).await;
        assert!(request.contains("authorization: Bearer test-ui-access-token\r\n"));
        assert!(!request.contains("untrusted-bearer"));
        stream
            .write_all(
                format!(
                    "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nX-Test: binary\r\n\r\n",
                    body.len()
                )
                .as_bytes(),
            )
            .await
            .unwrap();
        for chunk in body.chunks(313) {
            stream.write_all(chunk).await.unwrap();
            tokio::task::yield_now().await;
        }
    });
    let mut request = input(&connection, "/threads?limit=1");
    request
        .headers
        .push(("Authorization".into(), "Bearer untrusted-bearer".into()));
    let id = transport.create("main", request).unwrap().request_id;
    let head = transport.send("main", &id).await.unwrap();
    assert_eq!(head.status, 200);
    assert_eq!(
        head.url,
        format!("{}/threads?limit=1", connection.agent_server_url)
    );
    let mut received = Vec::new();
    loop {
        let bytes = transport.read("main", &id).await.unwrap();
        assert!(bytes.len() <= 65_536);
        if bytes.is_empty() {
            break;
        }
        received.extend(bytes);
    }
    assert_eq!(received, expected);
    transport.cancel("main", &id).unwrap();
    server.await.unwrap();
}

#[tokio::test]
async fn cancellation_before_send_does_not_open_a_socket() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let (transport, connection) = setup(listener.local_addr().unwrap().port());
    let id = transport
        .create("main", input(&connection, "/threads"))
        .unwrap()
        .request_id;
    assert_eq!(
        transport.cancel("other", &id).unwrap_err().category,
        AgentHttpErrorCategory::CallerMismatch
    );
    transport.cancel("main", &id).unwrap();
    transport.cancel("main", &id).unwrap();
    assert!(transport.send("main", &id).await.is_err());
    assert!(
        tokio::time::timeout(Duration::from_millis(40), listener.accept())
            .await
            .is_err()
    );
}

#[tokio::test]
async fn cancellation_drops_pending_body_io_without_a_run_cancel_request() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let (transport, connection) = setup(listener.local_addr().unwrap().port());
    let server = tokio::spawn(async move {
        let (mut stream, request) = accept_request(&listener).await;
        assert!(request.starts_with("GET /stream "));
        stream
            .write_all(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n1\r\nx\r\n")
            .await
            .unwrap();
        let mut byte = [0];
        assert_eq!(
            tokio::time::timeout(Duration::from_secs(2), stream.read(&mut byte))
                .await
                .unwrap()
                .unwrap(),
            0
        );
    });
    let id = transport
        .create("main", input(&connection, "/stream"))
        .unwrap()
        .request_id;
    transport.send("main", &id).await.unwrap();
    assert_eq!(transport.read("main", &id).await.unwrap(), b"x");
    let pending_transport = transport.clone();
    let pending_id = id.clone();
    let pending = tokio::spawn(async move { pending_transport.read("main", &pending_id).await });
    tokio::task::yield_now().await;
    transport.cancel("main", &id).unwrap();
    assert!(tokio::time::timeout(Duration::from_secs(1), pending)
        .await
        .unwrap()
        .unwrap()
        .is_err());
    server.await.unwrap();
}

#[tokio::test]
async fn stale_credential_and_connection_and_wrong_caller_cannot_reuse_resources() {
    let (transport, connection) = setup(2024);
    let mut wrong = input(&connection, "/threads");
    wrong.expected_ui_access_token = "different".into();
    assert_eq!(
        transport.create("main", wrong).unwrap_err().category,
        AgentHttpErrorCategory::StaleConnection
    );
    let id = transport
        .create("main", input(&connection, "/threads"))
        .unwrap()
        .request_id;
    assert_eq!(
        transport.send("other", &id).await.unwrap_err().category,
        AgentHttpErrorCategory::CallerMismatch
    );
    assert_eq!(
        transport.read("other", &id).await.unwrap_err().category,
        AgentHttpErrorCategory::CallerMismatch
    );
    transport.update_connection(&AgentServerLifecycleSnapshot::Stopped);
    transport.update_connection(&AgentServerLifecycleSnapshot::Ready {
        connection: connection.clone(),
    });
    assert!(transport.send("main", &id).await.is_err());
}

#[tokio::test]
async fn redirect_response_is_returned_without_following_location() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let target = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let (transport, connection) = setup(listener.local_addr().unwrap().port());
    let server = tokio::spawn(async move {
        let (mut stream, _) = accept_request(&listener).await;
        stream.write_all(format!("HTTP/1.1 302 Found\r\nLocation: http://127.0.0.1:{}/secret\r\nContent-Length: 0\r\n\r\n", target.local_addr().unwrap().port()).as_bytes()).await.unwrap();
        assert!(
            tokio::time::timeout(Duration::from_millis(100), target.accept())
                .await
                .is_err()
        );
    });
    let id = transport
        .create("main", input(&connection, "/redirect"))
        .unwrap()
        .request_id;
    assert_eq!(transport.send("main", &id).await.unwrap().status, 302);
    assert!(transport.read("main", &id).await.unwrap().is_empty());
    server.await.unwrap();
}

#[tokio::test]
async fn eight_open_streams_do_not_block_a_short_query() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let (transport, connection) = setup(listener.local_addr().unwrap().port());
    let (release, mut released) = oneshot::channel::<()>();
    let server = tokio::spawn(async move {
        let mut open = Vec::new();
        for _ in 0..8 {
            let (mut stream, _) = accept_request(&listener).await;
            stream
                .write_all(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n1\r\nx\r\n")
                .await
                .unwrap();
            open.push(stream);
        }
        let (mut query, request) = accept_request(&listener).await;
        assert!(request.starts_with("GET /state "));
        query
            .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}")
            .await
            .unwrap();
        let _ = (&mut released).await;
        drop(open);
    });
    let mut ids = Vec::new();
    for _ in 0..8 {
        let id = transport
            .create("main", input(&connection, "/stream"))
            .unwrap()
            .request_id;
        transport.send("main", &id).await.unwrap();
        assert_eq!(transport.read("main", &id).await.unwrap(), b"x");
        ids.push(id);
    }
    let id = transport
        .create("main", input(&connection, "/state"))
        .unwrap()
        .request_id;
    let head = tokio::time::timeout(Duration::from_secs(1), transport.send("main", &id))
        .await
        .unwrap()
        .unwrap();
    assert_eq!(head.status, 200);
    assert_eq!(transport.read("main", &id).await.unwrap(), b"{}");
    for id in ids {
        transport.cancel("main", &id).unwrap();
    }
    let _ = release.send(());
    server.await.unwrap();
}

#[tokio::test]
async fn replacement_closes_idle_stream_before_another_frontend_operation() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let (transport, connection) = setup(listener.local_addr().unwrap().port());
    let server = tokio::spawn(async move {
        let (mut stream, _) = accept_request(&listener).await;
        stream
            .write_all(b"HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\n\r\n")
            .await
            .unwrap();
        let mut byte = [0];
        assert_eq!(
            tokio::time::timeout(Duration::from_secs(1), stream.read(&mut byte))
                .await
                .unwrap()
                .unwrap(),
            0
        );
    });
    let id = transport
        .create("main", input(&connection, "/stream"))
        .unwrap()
        .request_id;
    transport.send("main", &id).await.unwrap();
    let mut replacement = connection.clone();
    replacement.ui_access_token =
        super::super::AgentUiAccessToken::from_secret("replacement-secret");
    transport.update_connection(&AgentServerLifecycleSnapshot::Ready {
        connection: replacement,
    });
    server.await.unwrap();
    assert!(transport.read("main", &id).await.is_err());
    assert_eq!(
        transport
            .create("main", input(&connection, "/threads"))
            .unwrap_err()
            .category,
        AgentHttpErrorCategory::StaleConnection
    );
}

#[tokio::test]
async fn cancel_pending_headers_and_window_destroy_release_io() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let (transport, connection) = setup(listener.local_addr().unwrap().port());
    let (accepted, wait_accepted) = oneshot::channel();
    let server = tokio::spawn(async move {
        let (mut stream, _) = accept_request(&listener).await;
        accepted.send(()).unwrap();
        let mut byte = [0];
        assert_eq!(
            tokio::time::timeout(Duration::from_secs(1), stream.read(&mut byte))
                .await
                .unwrap()
                .unwrap(),
            0
        );
    });
    let id = transport
        .create("main", input(&connection, "/stream"))
        .unwrap()
        .request_id;
    let other_id = transport
        .create("other", input(&connection, "/stream"))
        .unwrap()
        .request_id;
    let sending_transport = transport.clone();
    let send_id = id.clone();
    let sending = tokio::spawn(async move { sending_transport.send("main", &send_id).await });
    wait_accepted.await.unwrap();
    transport.cancel_window("main");
    assert!(tokio::time::timeout(Duration::from_secs(1), sending)
        .await
        .unwrap()
        .unwrap()
        .is_err());
    assert_eq!(
        transport.cancel("main", &other_id).unwrap_err().category,
        AgentHttpErrorCategory::CallerMismatch
    );
    transport.cancel("other", &other_id).unwrap();
    server.await.unwrap();
}

#[test]
fn loopback_transport_ignores_proxy_environment() {
    const CHILD: &str = "AGENT_HTTP_PROXY_TEST_CHILD";
    if std::env::var_os(CHILD).is_none() {
        let output = std::process::Command::new(std::env::current_exe().unwrap())
            .args([
                "--exact",
                "backend::agent::http_transport::tests::loopback_transport_ignores_proxy_environment",
                "--nocapture",
            ])
            .env(CHILD, "1")
            .env("HTTP_PROXY", "http://127.0.0.1:9")
            .env("HTTPS_PROXY", "http://127.0.0.1:9")
            .env("ALL_PROXY", "http://127.0.0.1:9")
            .env("NO_PROXY", "")
            .output()
            .unwrap();
        assert!(
            output.status.success(),
            "{}",
            String::from_utf8_lossy(&output.stderr)
        );
        return;
    }
    tokio::runtime::Runtime::new().unwrap().block_on(async {
        let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let (transport, connection) = setup(listener.local_addr().unwrap().port());
        let server = tokio::spawn(async move {
            let (mut stream, _) = accept_request(&listener).await;
            stream
                .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\n{}")
                .await
                .unwrap();
        });
        let id = transport
            .create("main", input(&connection, "/state"))
            .unwrap()
            .request_id;
        let head = tokio::time::timeout(Duration::from_secs(1), transport.send("main", &id))
            .await
            .unwrap()
            .unwrap();
        assert_eq!(head.status, 200);
        assert_eq!(transport.read("main", &id).await.unwrap(), b"{}");
        transport.cancel("main", &id).unwrap();
        server.await.unwrap();
    });
}

#[tokio::test]
async fn binary_request_body_and_headers_are_preserved() {
    let listener = TcpListener::bind("127.0.0.1:0").await.unwrap();
    let (transport, connection) = setup(listener.local_addr().unwrap().port());
    let server = tokio::spawn(async move {
        let (mut stream, request) = accept_request(&listener).await;
        assert!(request.starts_with("POST /upload "));
        assert!(request.contains("content-type: application/octet-stream\r\n"));
        let mut body = [0; 4];
        stream.read_exact(&mut body).await.unwrap();
        assert_eq!(body, [0, 255, 128, 10]);
        stream
            .write_all(b"HTTP/1.1 201 Created\r\nContent-Length: 0\r\n\r\n")
            .await
            .unwrap();
    });
    let mut request = input(&connection, "/upload");
    request.method = "POST".into();
    request
        .headers
        .push(("content-type".into(), "application/octet-stream".into()));
    request.body_base64 = Some("AP+ACg==".into());
    let id = transport.create("main", request).unwrap().request_id;
    assert_eq!(transport.send("main", &id).await.unwrap().status, 201);
    assert!(transport.read("main", &id).await.unwrap().is_empty());
    transport.cancel("main", &id).unwrap();
    server.await.unwrap();
}

#[test]
fn target_validation_accepts_only_canonical_loopback_relative_urls() {
    assert!(validate_target(
        "http://127.0.0.1:2024",
        "/threads/search?limit=20"
    ));
    for path in [
        "https://example.com",
        "//example.com",
        "/\\example.com",
        "/a/../internal",
        "/%2e%2e/internal",
        "/a#fragment",
        "/a\r\nHost: evil",
    ] {
        assert!(!validate_target("http://127.0.0.1:2024", path), "{path}");
    }
    for origin in [
        "http://localhost:2024",
        "http://127.0.0.1:0",
        "http://127.0.0.1:2024/",
        "https://127.0.0.1:2024",
        "http://127.0.0.1:02024",
        "http://127.0.0.1:2024@evil",
    ] {
        assert!(!validate_target(origin, "/threads"), "{origin}");
    }
}

#[test]
fn rejects_network_escape_and_invalid_input_without_exposing_credentials() {
    let (transport, connection) = setup(2024);
    let mut request = input(&connection, "/threads");
    request
        .headers
        .push(("x-sensitive".into(), "private-header".into()));
    request.body_base64 = Some("private-body".into());
    let debug = format!("{request:?}");
    for secret in ["test-ui-access-token", "private-header", "private-body"] {
        assert!(!debug.contains(secret));
    }
    for (method, path, header, body) in [
        ("CONNECT", "/threads", None, None),
        ("GET", "//example.com", None, None),
        ("GET", "/threads", Some(("Host", "example.com")), None),
        ("GET", "/threads", Some(("x-test", "bad\r\nheader")), None),
        ("POST", "/threads", None, Some("not-base64")),
    ] {
        let mut request = input(&connection, path);
        request.method = method.into();
        request.headers = header
            .into_iter()
            .map(|(name, value)| (name.to_owned(), value.to_owned()))
            .collect();
        request.body_base64 = body.map(str::to_owned);
        let error = transport.create("main", request).unwrap_err();
        assert_eq!(error.category, AgentHttpErrorCategory::InvalidRequest);
        assert_eq!(
            serde_json::to_value(error).unwrap(),
            serde_json::json!({"category": "invalidRequest", "retryable": false})
        );
    }
}

#[test]
fn request_capacity_is_released_by_cancel_and_lifecycle_shutdown() {
    let (transport, connection) = setup(2024);
    let mut ids = Vec::new();
    for _ in 0..128 {
        ids.push(
            transport
                .create("main", input(&connection, "/stream"))
                .unwrap()
                .request_id,
        );
    }
    assert_eq!(
        transport
            .create("main", input(&connection, "/stream"))
            .unwrap_err()
            .category,
        AgentHttpErrorCategory::CapacityExceeded
    );
    transport.cancel("main", &ids[0]).unwrap();
    transport
        .create("main", input(&connection, "/stream"))
        .unwrap();
    transport.update_connection(&AgentServerLifecycleSnapshot::Stopped);
    transport.update_connection(&AgentServerLifecycleSnapshot::Ready {
        connection: connection.clone(),
    });
    transport
        .create("main", input(&connection, "/stream"))
        .unwrap();
}
