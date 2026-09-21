use desktop_core::plugins::{
    host::types::{PluginError, ReleaseManifestV1},
    rhino::{
        bridge_control::{validate_registration, BridgeReleaseIdentity},
        lifecycle::{
            AuthenticatedBridge, LifecycleAction, LifecycleAdmission, LifecyclePhase,
            RhinoLifecycle,
        },
        state::{InstallationStateV1, ReleaseIdentityV1, SoftwareStateV1},
    },
};
use semver::Version;
use serde_json::{json, Value};

#[path = "fixtures/plugins/rhino_release.rs"]
mod rhino_release;

const PLUGIN_ID: &str = "74a1e8f4-1134-4686-a3e5-ee8bf393dec9";
const CONTRACT_DIGEST: &str =
    "sha256:6666666666666666666666666666666666666666666666666666666666666666";
const CAPABILITY_DIGEST: &str =
    "sha256:7777777777777777777777777777777777777777777777777777777777777777";

fn release(digest: char) -> ReleaseIdentityV1 {
    ReleaseIdentityV1 {
        package_id: "rhino".into(),
        version: Version::new(0, 1, 0),
        sha256: format!("sha256:{}", digest.to_string().repeat(64)),
    }
}

fn lifecycle() -> RhinoLifecycle {
    RhinoLifecycle::new(
        Some(release('a')),
        LifecycleAdmission {
            software: SoftwareStateV1::Compatible,
            installation: InstallationStateV1::Installed,
            agent_credential_available: true,
        },
    )
}

fn bridge(digest: char, generation: u64) -> AuthenticatedBridge {
    AuthenticatedBridge {
        release_digest: format!("sha256:{}", digest.to_string().repeat(64)),
        generation,
        port: 54000,
        capability_digest: format!("sha256:{}", "b".repeat(64)),
    }
}

fn registration(provider_build_id: &str) -> Value {
    json!({
        "schemaVersion": 1,
        "kind": "register",
        "protocol": "rhino-mcp-control-v1",
        "pluginId": PLUGIN_ID,
        "bridgeVersion": "0.1.0",
        "bridgeContractVersion": 1,
        "rhinoMajor": 8,
        "providerBuildId": provider_build_id,
        "contractDigest": CONTRACT_DIGEST,
        "capabilityDigest": CAPABILITY_DIGEST
    })
}

fn signed_release(provider_build_id: &str) -> BridgeReleaseIdentity {
    let mut value = rhino_release::release();
    value["providerBuildId"] = json!(provider_build_id);
    let release = ReleaseManifestV1::decode(&serde_json::to_vec(&value).unwrap()).unwrap();
    BridgeReleaseIdentity::from_release(&release).unwrap()
}

fn activate(lifecycle: &RhinoLifecycle) {
    lifecycle.begin_connect().unwrap();
    assert_eq!(
        lifecycle.authenticate_bridge(bridge('a', 1)).unwrap(),
        LifecycleAction::StartProvider { generation: 1 }
    );
    lifecycle.provider_ready(1).unwrap();
    lifecycle.agent_discovered(1).unwrap();
}

#[test]
fn update_revokes_release_a_before_rejecting_its_still_loaded_bridge() {
    let lifecycle = lifecycle();
    activate(&lifecycle);

    assert_eq!(
        lifecycle
            .replace_release(Some(release('c')), InstallationStateV1::ActivationPending,)
            .unwrap(),
        LifecycleAction::RevokeAndStopProvider { generation: 1 }
    );
    assert_eq!(lifecycle.phase(), LifecyclePhase::ActivationPending);
    lifecycle.begin_connect().unwrap();
    assert!(lifecycle.authenticate_bridge(bridge('a', 2)).is_err());
    assert_eq!(lifecycle.phase(), LifecyclePhase::Connecting);
    assert!(lifecycle.agent_discovered(2).is_err());
}

#[test]
fn uninstall_revokes_attachment_and_rejects_a_late_bridge_registration() {
    let lifecycle = lifecycle();
    activate(&lifecycle);

    lifecycle
        .replace_release(None, InstallationStateV1::NotInstalled)
        .unwrap();
    assert_eq!(lifecycle.phase(), LifecyclePhase::WaitingForRhino);
    assert!(lifecycle.begin_connect().is_err());
    assert!(lifecycle.authenticate_bridge(bridge('a', 2)).is_err());
}

#[test]
fn current_bridge_build_is_admitted_but_still_loaded_release_a_is_rejected() {
    let build_a = format!("sha256:{}", "8".repeat(64));
    let build_b = format!("sha256:{}", "9".repeat(64));
    let release_b = signed_release(&build_b);

    assert!(validate_registration(
        &serde_json::to_vec(&registration(&build_b)).unwrap(),
        &release_b
    )
    .is_ok());
    assert_eq!(
        validate_registration(
            &serde_json::to_vec(&registration(&build_a)).unwrap(),
            &release_b
        ),
        Err(PluginError::AttachmentRejected)
    );
}
