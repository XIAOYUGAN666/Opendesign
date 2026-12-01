use desktop_core::backend::api::{probe_api_server, ApiServerReadinessObservation};
use std::net::{Ipv4Addr, SocketAddr};

#[test]
fn readiness_rejects_non_loopback_addresses_without_a_network_request() {
    assert_eq!(
        probe_api_server(SocketAddr::from(([127, 0, 0, 2], 8124))),
        ApiServerReadinessObservation::UnexpectedResponder
    );
    assert_eq!(
        probe_api_server(SocketAddr::from((Ipv4Addr::LOCALHOST, 0))),
        ApiServerReadinessObservation::NotReady
    );
}
