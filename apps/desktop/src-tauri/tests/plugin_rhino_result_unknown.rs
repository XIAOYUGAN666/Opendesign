use desktop_core::plugins::rhino::{
    lifecycle::{
        AuthenticatedBridge, LifecycleAction, LifecycleAdmission, LifecyclePhase, ProviderRecovery,
        RhinoLifecycle,
    },
    state::{InstallationStateV1, ReleaseIdentityV1, SoftwareStateV1},
};
use semver::Version;

fn lifecycle() -> RhinoLifecycle {
    RhinoLifecycle::new(
        Some(ReleaseIdentityV1 {
            package_id: "rhino".into(),
            version: Version::new(0, 1, 0),
            sha256: format!("sha256:{}", "a".repeat(64)),
        }),
        LifecycleAdmission {
            software: SoftwareStateV1::Compatible,
            installation: InstallationStateV1::Installed,
            agent_credential_available: true,
        },
    )
}

fn bridge(generation: u64) -> AuthenticatedBridge {
    AuthenticatedBridge {
        release_digest: format!("sha256:{}", "a".repeat(64)),
        generation,
        port: 54000,
        capability_digest: format!("sha256:{}", "b".repeat(64)),
    }
}

fn ready(lifecycle: &RhinoLifecycle, generation: u64) {
    lifecycle.begin_connect().unwrap();
    assert_eq!(
        lifecycle.authenticate_bridge(bridge(generation)).unwrap(),
        LifecycleAction::StartProvider { generation }
    );
    lifecycle.provider_ready(generation).unwrap();
    lifecycle.agent_discovered(generation).unwrap();
}

#[test]
fn post_dispatch_provider_loss_is_unknown_and_never_replayed() {
    let lifecycle = lifecycle();
    ready(&lifecycle, 1);

    let failure = lifecycle.provider_failed(1, true).unwrap();
    assert!(failure.revoke_agent_attachment);
    assert!(failure.result_unknown);
    assert!(!failure.replay_request);
    assert_eq!(failure.recovery, ProviderRecovery::RestartOnce);
    assert_eq!(lifecycle.phase(), LifecyclePhase::Connecting);
}

#[test]
fn a_second_crash_waits_for_explicit_retry_after_one_automatic_restart() {
    let lifecycle = lifecycle();
    ready(&lifecycle, 1);
    assert_eq!(
        lifecycle.provider_failed(1, false).unwrap().recovery,
        ProviderRecovery::RestartOnce
    );
    ready(&lifecycle, 2);
    assert_eq!(
        lifecycle.provider_failed(2, false).unwrap().recovery,
        ProviderRecovery::AwaitExplicitRetry
    );
    assert_eq!(lifecycle.phase(), LifecyclePhase::ProviderExited);
    assert_eq!(
        lifecycle.retry_plugin().unwrap(),
        LifecyclePhase::Connecting
    );
}

#[test]
fn marking_the_first_authenticated_bridge_installed_does_not_reset_crash_budget() {
    let lifecycle = RhinoLifecycle::new(
        Some(ReleaseIdentityV1 {
            package_id: "rhino".into(),
            version: Version::new(0, 1, 0),
            sha256: format!("sha256:{}", "a".repeat(64)),
        }),
        LifecycleAdmission {
            software: SoftwareStateV1::Compatible,
            installation: InstallationStateV1::ActivationPending,
            agent_credential_available: true,
        },
    );
    ready(&lifecycle, 1);
    assert_eq!(
        lifecycle
            .replace_release(
                Some(ReleaseIdentityV1 {
                    package_id: "rhino".into(),
                    version: Version::new(0, 1, 0),
                    sha256: format!("sha256:{}", "a".repeat(64)),
                }),
                InstallationStateV1::Installed,
            )
            .unwrap(),
        LifecycleAction::NoActiveProvider
    );
    assert_eq!(
        lifecycle.provider_failed(1, false).unwrap().recovery,
        ProviderRecovery::RestartOnce
    );
    ready(&lifecycle, 2);
    assert_eq!(
        lifecycle.provider_failed(2, false).unwrap().recovery,
        ProviderRecovery::AwaitExplicitRetry
    );
}
