use opendesign_desktop_host::agent_server::{probe_langgraph_server, ReadinessObservation};

#[test]
fn readiness_probe_rejects_an_unavailable_loopback_server() {
    let listener = std::net::TcpListener::bind("127.0.0.1:0").expect("bind probe port");
    let address = listener.local_addr().expect("probe address");
    drop(listener);

    assert_eq!(
        probe_langgraph_server(address),
        ReadinessObservation::NotReady
    );
}
