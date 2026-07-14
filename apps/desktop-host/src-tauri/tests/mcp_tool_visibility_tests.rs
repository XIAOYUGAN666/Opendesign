use opendesign_desktop_host::services::mcp_tool_visibility::{
    list_visible_mcp_tools, visibility_control_path, visibility_request_body,
};
use std::{
    io::{Read, Write},
    net::TcpListener,
    sync::mpsc,
    thread,
    time::Duration,
};

#[test]
fn visibility_control_path_is_local_fastmcp_route() {
    assert_eq!(
        visibility_control_path("http://127.0.0.1:8765/mcp"),
        "/opendesign/visibility/tools"
    );
}

#[test]
fn visibility_request_body_uses_tool_name_and_enabled_flag() {
    let body = visibility_request_body("run_rfem_script", false);

    assert_eq!(body, r#"{"toolName":"run_rfem_script","enabled":false}"#);
}

#[tokio::test]
async fn visibility_client_sends_bearer_control_token() {
    let (endpoint, request_rx, handle) = spawn_visibility_server(
        200,
        r#"{"serverId":"dlubal-rfem-mcp_server","tools":[]}"#,
    );

    let snapshot = list_visible_mcp_tools(&endpoint, "control-token")
        .await
        .expect("visibility snapshot");
    let request = request_rx
        .recv_timeout(Duration::from_secs(1))
        .expect("request");

    assert_eq!(snapshot.server_id, "dlubal-rfem-mcp_server");
    assert!(request.contains("Authorization: Bearer control-token\r\n"));
    handle.join().expect("visibility server");
}

fn spawn_visibility_server(
    status: u16,
    body: &'static str,
) -> (String, mpsc::Receiver<String>, thread::JoinHandle<()>) {
    let listener = TcpListener::bind("127.0.0.1:0").expect("listener");
    let endpoint = format!("http://{}/mcp", listener.local_addr().expect("address"));
    let (request_tx, request_rx) = mpsc::channel();
    let handle = thread::spawn(move || {
        let (mut stream, _) = listener.accept().expect("connection");
        let mut buffer = [0_u8; 4096];
        let bytes = stream.read(&mut buffer).expect("request bytes");
        request_tx
            .send(String::from_utf8_lossy(&buffer[..bytes]).into_owned())
            .expect("request delivery");
        let response = format!(
            "HTTP/1.1 {status} OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
            body.len()
        );
        stream.write_all(response.as_bytes()).expect("response");
    });
    (endpoint, request_rx, handle)
}
