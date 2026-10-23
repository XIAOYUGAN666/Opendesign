use std::{
    io::{Read, Write},
    net::TcpListener,
    thread,
};

use desktop_core::skills::{agent_connection::AgentSkillClient, snapshot::SkillHostSnapshotV1};

#[tokio::test]
async fn publishes_only_to_fixed_authenticated_loopback_and_checks_ack() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    let worker = thread::spawn(move || {
        let (mut stream, _) = listener.accept().unwrap();
        stream
            .set_read_timeout(Some(std::time::Duration::from_secs(5)))
            .unwrap();
        let mut request = vec![0u8; 8192];
        let count = stream.read(&mut request).unwrap();
        let request = String::from_utf8_lossy(&request[..count]);
        assert!(request.starts_with("PUT /skill-runtime/host-snapshot HTTP/1.1"));
        assert!(request
            .to_ascii_lowercase()
            .contains("authorization: bearer 0123456789abcdef0123456789abcdef"));
        let body = r#"{"schemaVersion":1,"revision":0,"hostGeneration":"test-generation","hostRevision":0,"skills":[]}"#;
        write!(
            stream,
            "HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: {}\r\n\r\n{}",
            body.len(),
            body
        )
        .unwrap();
    });
    let client = AgentSkillClient::new(
        &format!("http://127.0.0.1:{port}"),
        "0123456789abcdef0123456789abcdef".into(),
    )
    .unwrap();
    let snapshot = SkillHostSnapshotV1 {
        schema_version: 1.try_into().unwrap(),
        host_generation: "test-generation".to_owned().try_into().unwrap(),
        revision: 0,
        skills: vec![],
    };
    assert!(client.publish(&snapshot).await.is_ok());
    worker.join().unwrap();
    assert!(AgentSkillClient::new(
        "http://localhost:2024",
        "0123456789abcdef0123456789abcdef".into()
    )
    .is_err());
}
