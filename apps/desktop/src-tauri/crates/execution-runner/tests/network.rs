use std::sync::Arc;
use std::time::Duration;

use base64::Engine;
use execution_runner::network_proxy::{HttpProxy, NetworkApprovals};
use execution_runner::protocol::{ExecutionEvent, ExecutionId};
use execution_runner::receipts::Receipts;
use tokio::io::{AsyncReadExt, AsyncWriteExt};
use tokio::net::{TcpListener, TcpStream};
use tokio_util::sync::CancellationToken;

#[tokio::test]
async fn approved_destination_resumes_original_connection_and_other_port_still_requires_approval() {
    tokio::time::timeout(Duration::from_secs(8), async {
        let fixture = tempfile::tempdir().unwrap();
        let receipts = Arc::new(Receipts::open(fixture.path()).unwrap());
        let id: ExecutionId = "d".repeat(64).parse().unwrap();
        assert!(receipts.claim(&id, "curl invocation").unwrap());
        let cancel = CancellationToken::new();
        let approvals = Arc::new(NetworkApprovals::new(
            id.clone(),
            Arc::clone(&receipts),
            vec![],
            cancel.clone(),
        ));
        let proxy = HttpProxy::start(Arc::clone(&approvals)).await.unwrap();
        let first = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let second = TcpListener::bind("127.0.0.1:0").await.unwrap();
        let first_addr = first.local_addr().unwrap();
        let second_addr = second.local_addr().unwrap();
        let mut original = connect(&proxy.endpoint, &first_addr.to_string()).await;
        let (cursor, request_id, port) = next_request(&receipts, &id, 1).await;
        assert_eq!(first_addr.port(), port);
        assert!(
            tokio::time::timeout(Duration::from_millis(70), first.accept())
                .await
                .is_err()
        );
        assert!(approvals.resolve(request_id, true).await);
        let (mut upstream, _) = first.accept().await.unwrap();
        let mut payload = [0; 1024];
        let size = upstream.read(&mut payload).await.unwrap();
        assert!(payload[..size].starts_with(b"GET /example HTTP/1.1"));
        upstream
            .write_all(b"HTTP/1.1 200 OK\r\nContent-Length: 2\r\n\r\nOK")
            .await
            .unwrap();
        let mut output = String::new();
        original.read_to_string(&mut output).await.unwrap();
        assert!(output.contains("200 OK"));

        let mut unapproved = connect(&proxy.endpoint, &second_addr.to_string()).await;
        let (_, second_id, port) = next_request(&receipts, &id, cursor).await;
        assert_eq!(second_addr.port(), port);
        assert_ne!(request_id, second_id);
        assert!(approvals.resolve(second_id, false).await);
        output.clear();
        unapproved.read_to_string(&mut output).await.unwrap();
        assert!(output.contains("403 Forbidden"));
        assert!(
            tokio::time::timeout(Duration::from_millis(70), second.accept())
                .await
                .is_err()
        );
        cancel.cancel();
    })
    .await
    .unwrap();
}

async fn connect(proxy: &str, host: &str) -> TcpStream {
    let (auth, socket) = proxy
        .strip_prefix("http://")
        .unwrap()
        .split_once('@')
        .unwrap();
    let token = base64::engine::general_purpose::STANDARD.encode(auth);
    let mut client = TcpStream::connect(socket).await.unwrap();
    client.write_all(format!("GET http://{host}/example HTTP/1.1\r\nHost: {host}\r\nProxy-Authorization: Basic {token}\r\n\r\n").as_bytes()).await.unwrap();
    client
}

async fn next_request(receipts: &Receipts, id: &ExecutionId, after: u64) -> (u64, uuid::Uuid, u16) {
    loop {
        let update = receipts.get_after(id, Some(after)).unwrap().unwrap();
        if let Some(ExecutionEvent::NetworkApprovalRequired {
            request_id, port, ..
        }) = update.event
        {
            return (update.cursor, request_id, port);
        }
        tokio::time::sleep(Duration::from_millis(8)).await;
    }
}
