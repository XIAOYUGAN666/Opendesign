use desktop_core::plugins::rhino::{
    lifecycle::{
        AuthenticatedBridge, LifecycleAction, LifecycleAdmission, LifecyclePhase, RhinoLifecycle,
    },
    state::{InstallationStateV1, ReleaseIdentityV1, SoftwareStateV1},
};
use semver::Version;

#[test]
fn generic_provider_commit_is_bound_to_the_live_bridge_lease() {
    let lifecycle = RhinoLifecycle::new(
        Some(release('a')),
        admission(
            SoftwareStateV1::Compatible,
            InstallationStateV1::Installed,
            true,
        ),
    );
    let committed = std::cell::Cell::new(false);
    assert!(lifecycle
        .with_authenticated_bridge(1, || {
            committed.set(true);
            Ok(())
        })
        .is_err());
    assert!(!committed.get());
    lifecycle.begin_connect().unwrap();
    lifecycle.authenticate_bridge(bridge('a', 1)).unwrap();
    // A new MCP resource can have another generation; only the native lease is checked here.
    assert_eq!(
        lifecycle.authenticated_bridge_generation().unwrap(),
        Some(1)
    );
    assert!(lifecycle.with_authenticated_bridge(2, || Ok(())).is_err());
    lifecycle
        .with_authenticated_bridge(1, || {
            committed.set(true);
            Ok(())
        })
        .unwrap();
    assert!(committed.get());
    lifecycle.bridge_disconnected(1).unwrap();
    committed.set(false);
    assert_eq!(lifecycle.authenticated_bridge_generation().unwrap(), None);
    assert!(lifecycle
        .with_authenticated_bridge(1, || {
            committed.set(true);
            Ok(())
        })
        .is_err());
    assert!(!committed.get());
}

fn release(digest: char) -> ReleaseIdentityV1 {
    ReleaseIdentityV1 {
        package_id: "rhino".into(),
        version: Version::new(0, 1, 0),
        sha256: format!("sha256:{}", digest.to_string().repeat(64)),
    }
}

fn admission(
    software: SoftwareStateV1,
    installation: InstallationStateV1,
    agent_credential_available: bool,
) -> LifecycleAdmission {
    LifecycleAdmission {
        software,
        installation,
        agent_credential_available,
    }
}

fn bridge(release_digest: char, generation: u64) -> AuthenticatedBridge {
    AuthenticatedBridge {
        release_digest: format!("sha256:{}", release_digest.to_string().repeat(64)),
        generation,
        port: 54000,
        capability_digest: format!("sha256:{}", "b".repeat(64)),
    }
}

#[test]
fn authenticated_bridge_follows_wait_connect_provider_discovery_ready_order() {
    let lifecycle = RhinoLifecycle::new(
        Some(release('a')),
        admission(
            SoftwareStateV1::Compatible,
            InstallationStateV1::Installed,
            true,
        ),
    );

    assert_eq!(lifecycle.phase(), LifecyclePhase::WaitingForRhino);
    assert_eq!(
        lifecycle.begin_connect().unwrap(),
        LifecyclePhase::Connecting
    );
    assert_eq!(
        lifecycle.authenticate_bridge(bridge('a', 1)).unwrap(),
        LifecycleAction::StartProvider { generation: 1 }
    );
    assert_eq!(lifecycle.phase(), LifecyclePhase::StartingProvider);
    assert_eq!(
        lifecycle.provider_ready(1).unwrap(),
        LifecyclePhase::DiscoveringTools
    );
    assert_eq!(
        lifecycle.agent_discovered(1).unwrap(),
        LifecyclePhase::Ready
    );
}

#[test]
fn agent_detachment_clears_ready_without_invalidating_the_bridge_generation() {
    let lifecycle = RhinoLifecycle::new(
        Some(release('a')),
        admission(
            SoftwareStateV1::Compatible,
            InstallationStateV1::Installed,
            true,
        ),
    );
    lifecycle.begin_connect().unwrap();
    lifecycle.authenticate_bridge(bridge('a', 1)).unwrap();
    lifecycle.provider_ready(1).unwrap();
    lifecycle.agent_discovered(1).unwrap();

    assert_eq!(
        lifecycle.agent_detached(1).unwrap(),
        LifecyclePhase::DiscoveringTools
    );
    assert_eq!(lifecycle.phase(), LifecyclePhase::DiscoveringTools);
    assert_eq!(
        lifecycle.agent_discovered(1).unwrap(),
        LifecyclePhase::Ready
    );
}

#[test]
fn provider_start_is_denied_for_software_installation_and_agent_gates() {
    let cases = [
        (
            admission(
                SoftwareStateV1::NotDetected,
                InstallationStateV1::Installed,
                true,
            ),
            LifecyclePhase::WaitingForRhino,
        ),
        (
            admission(
                SoftwareStateV1::Unsupported,
                InstallationStateV1::Installed,
                true,
            ),
            LifecyclePhase::WaitingForRhino,
        ),
        (
            admission(
                SoftwareStateV1::Compatible,
                InstallationStateV1::NotInstalled,
                true,
            ),
            LifecyclePhase::WaitingForRhino,
        ),
        (
            admission(
                SoftwareStateV1::Compatible,
                InstallationStateV1::RepairRequired,
                true,
            ),
            LifecyclePhase::RepairRequired,
        ),
        (
            admission(
                SoftwareStateV1::Compatible,
                InstallationStateV1::Installed,
                false,
            ),
            LifecyclePhase::WaitingForRhino,
        ),
    ];

    for (prerequisites, expected_phase) in cases {
        let lifecycle = RhinoLifecycle::new(Some(release('a')), prerequisites);
        assert!(lifecycle.begin_connect().is_err());
        assert_eq!(lifecycle.phase(), expected_phase);
    }
}

#[test]
fn manual_stop_detaches_provider_until_an_explicit_start_request() {
    let lifecycle = RhinoLifecycle::new(
        Some(release('a')),
        admission(
            SoftwareStateV1::Compatible,
            InstallationStateV1::Installed,
            true,
        ),
    );
    lifecycle.begin_connect().unwrap();
    lifecycle.authenticate_bridge(bridge('a', 1)).unwrap();
    lifecycle.provider_ready(1).unwrap();
    lifecycle.agent_discovered(1).unwrap();

    assert_eq!(
        lifecycle.stop_by_user().unwrap(),
        LifecycleAction::RevokeAndStopProvider { generation: 1 }
    );
    assert!(lifecycle.begin_connect().is_err());
    assert_eq!(
        lifecycle.retry_plugin().unwrap(),
        LifecyclePhase::Connecting
    );
}

#[test]
fn bridge_lease_advances_when_provider_preparation_never_committed() {
    let lifecycle = RhinoLifecycle::new(
        Some(release('a')),
        admission(
            SoftwareStateV1::Compatible,
            InstallationStateV1::Installed,
            true,
        ),
    );
    lifecycle.begin_connect().unwrap();
    assert_eq!(lifecycle.next_bridge_generation(1).unwrap(), 1);
    lifecycle.authenticate_bridge(bridge('a', 1)).unwrap();
    // Provider preparation was refused; no MCP resource revision advanced.
    lifecycle.bridge_disconnected(1).unwrap();
    lifecycle.begin_connect().unwrap();
    assert_eq!(lifecycle.next_bridge_generation(1).unwrap(), 2);
    lifecycle.authenticate_bridge(bridge('a', 2)).unwrap();
    assert_eq!(
        lifecycle.authenticated_bridge_generation().unwrap(),
        Some(2)
    );
    lifecycle.bridge_disconnected(2).unwrap();
    assert_eq!(lifecycle.next_bridge_generation(7).unwrap(), 7);
}
