use std::{
    io::{Read, Write},
    net::{SocketAddr, TcpListener},
    path::{Path, PathBuf},
    thread,
};

use opendesign_desktop_host::services::process_supervisor::{
    agent_server_spawn_decision_for_addr, default_agent_server_command, default_agent_server_cwd,
    AgentServerSpawnDecision,
};

#[test]
fn defaults_agent_server_to_uv_langgraph_dev_command() {
    let command = default_agent_server_command();
    assert_eq!(command.program, PathBuf::from("uv"));
    assert_eq!(
        command.args,
        vec!["run".to_string(), "langgraph".to_string()]
    );
    assert!(default_agent_server_cwd().ends_with(Path::new("apps/backend/agent-server")));
}

#[tokio::test]
async fn skips_spawn_when_agent_server_port_is_already_reachable() {
    let listener = TcpListener::bind("127.0.0.1:0").expect("bind test listener");
    let addr = listener.local_addr().expect("listener addr");
    let server = thread::spawn(move || {
        let (mut stream, _) = listener.accept().expect("accept health check");
        let mut request = [0; 256];
        let _ = stream.read(&mut request).expect("read health check");
        stream
            .write_all(
                b"HTTP/1.1 200 OK\r\nContent-Length: 11\r\nConnection: close\r\n\r\n{\"ok\":true}",
            )
            .expect("write health check response");
    });

    let decision = agent_server_spawn_decision_for_addr(addr).await;
    server.join().expect("health server thread");

    assert_eq!(decision, AgentServerSpawnDecision::AlreadyRunning);
}

#[tokio::test]
async fn spawns_when_agent_server_port_is_not_reachable() {
    let listener = TcpListener::bind("127.0.0.1:0").expect("bind test listener");
    let addr: SocketAddr = listener.local_addr().expect("listener addr");
    drop(listener);

    let decision = agent_server_spawn_decision_for_addr(addr).await;

    assert_eq!(decision, AgentServerSpawnDecision::Spawn);
}
