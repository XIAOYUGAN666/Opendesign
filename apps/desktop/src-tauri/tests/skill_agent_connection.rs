use std::{
    io::{Read, Write},
    net::TcpListener,
    thread,
};

use desktop_core::skills::{agent_connection::AgentSkillClient, snapshot::SkillHostSnapshotV1};

#[tokio::test]
async fn readback_does_not_acknowledge_disabled_package_skill() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    let digest = format!("sha256:{}", "a".repeat(64));
    let source = format!("package-{}", "a".repeat(16));
    let id = format!("{source}--example");
    let body = serde_json::json!({"schemaVersion":1,"revision":1,"hostGeneration":"test-generation","hostRevision":1,"skills":[{"id":id,"digest":digest,"synced":true,"enabled":false}]}).to_string();
    let worker = thread::spawn(move || {
        let (mut stream, _) = listener.accept().unwrap();
        let mut request = [0_u8; 4096];
        assert!(stream.read(&mut request).unwrap() > 0);
        write!(
            stream,
            "HTTP/1.1 200 OK\r\ncontent-type: application/json\r\ncontent-length: {}\r\n\r\n{}",
            body.len(),
            body
        )
        .unwrap();
    });
    let value = serde_json::json!({"schemaVersion":1,"hostGeneration":"test-generation","revision":1,"skills":[{
        "id": id, "digest": digest, "source":"package", "trusted":true,
        "sourceIdentity":{"kind":"package","sourceId":source,"skillId":"example","packageIdentity":{"kind":"local","packageId":"local-example"},"contentDigest":digest},
        "files":[{"relativePath":"SKILL.md","digest":digest,"contentBase64":""}]
    }]});
    let snapshot: SkillHostSnapshotV1 = serde_json::from_value(value).unwrap();
    let client = AgentSkillClient::new(
        &format!("http://127.0.0.1:{port}"),
        "0123456789abcdef0123456789abcdef".into(),
    )
    .unwrap();
    assert!(!client.is_acknowledged(&snapshot).await.unwrap());
    worker.join().unwrap();
}

#[tokio::test]
async fn readback_checks_exact_snapshot_identity_without_resubmitting() {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let port = listener.local_addr().unwrap().port();
    let worker = thread::spawn(move || {
        let (mut stream, _) = listener.accept().unwrap();
        let mut request = [0_u8; 4096];
        let count = stream.read(&mut request).unwrap();
        assert!(String::from_utf8_lossy(&request[..count])
            .starts_with("GET /skill-runtime/status HTTP/1.1"));
        let body = r#"{"schemaVersion":1,"revision":0,"hostGeneration":"test-generation","hostRevision":4,"skills":[]}"#;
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
        revision: 4,
        skills: vec![],
    };
    assert!(client.is_acknowledged(&snapshot).await.unwrap());
    worker.join().unwrap();
}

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
