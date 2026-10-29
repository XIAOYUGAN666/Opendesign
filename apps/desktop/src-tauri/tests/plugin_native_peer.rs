use desktop_core::plugins::host::{
    connector_control::{ConnectionBindingV1, ConnectorBootstrapNativePeerV3, PrivateText},
    native_peer::{NativePeerBroker, NativePeerExpectation},
    types::{PluginError, ReleaseManifestV1},
};
use serde_json::{json, Value};

#[path = "fixtures/plugins/rhino_release.rs"]
mod rhino_release;

const PLUGIN_ID: &str = "74a1e8f4-1134-4686-a3e5-ee8bf393dec9";
const CONTRACT_DIGEST: &str =
    "sha256:6666666666666666666666666666666666666666666666666666666666666666";
const CAPABILITY_DIGEST: &str =
    "sha256:7777777777777777777777777777777777777777777777777777777777777777";

fn registration(build_id: &str) -> Value {
    json!({
        "schemaVersion": 1,
        "kind": "register",
        "protocol": "rhino-mcp-control-v1",
        "pluginId": PLUGIN_ID,
        "bridgeVersion": "0.1.0",
        "bridgeContractVersion": 1,
        "rhinoMajor": 8,
        "connectorBuildId": build_id,
        "contractDigest": CONTRACT_DIGEST,
        "capabilityDigest": CAPABILITY_DIGEST
    })
}

fn signed_release(build_id: &str) -> ReleaseManifestV1 {
    let mut value = rhino_release::release();
    value["connectorBuildId"] = json!(build_id);
    ReleaseManifestV1::decode(&serde_json::to_vec(&value).unwrap()).unwrap()
}

fn peer(generation: u64, software_instance_id: &str) -> ConnectorBootstrapNativePeerV3 {
    ConnectorBootstrapNativePeerV3 {
        host: "127.0.0.1".into(),
        port: 54001,
        token: PrivateText::new(format!(
            "native-peer-token-{generation}-01234567890123456789"
        )),
        generation,
        connector_build_id: format!("sha256:{}", "8".repeat(64)),
        contract_digest: CONTRACT_DIGEST.into(),
        software_instance_id: software_instance_id.into(),
    }
}

fn broker() -> NativePeerBroker {
    NativePeerBroker::new(NativePeerExpectation {
        binding: ConnectionBindingV1 {
            package_id: "rhino".into(),
            release_digest: format!("sha256:{}", "a".repeat(64)),
            connector_instance_id: format!("ci_{}", "b".repeat(32)),
            generation: 1,
            configuration_revision: 1,
            secret_revision: 0,
        },
        connector_build_id: format!("sha256:{}", "8".repeat(64)),
        contract_digest: CONTRACT_DIGEST.into(),
        software_instance_id: "si_rhino_session".into(),
    })
}

#[test]
fn signed_native_component_must_match_the_current_connector_build() {
    let current = format!("sha256:{}", "9".repeat(64));
    let release = signed_release(&current);
    let current_registration = serde_json::to_vec(&registration(&current)).unwrap();
    assert!(
        desktop_core::plugins::rhino::bridge_control::validate_registration(
            &current_registration,
            &desktop_core::plugins::rhino::bridge_control::BridgeReleaseIdentity::from_release(
                &release
            )
            .unwrap()
        )
        .is_ok()
    );

    let old = format!("sha256:{}", "8".repeat(64));
    let stale = serde_json::to_vec(&registration(&old)).unwrap();
    assert_eq!(
        desktop_core::plugins::rhino::bridge_control::validate_registration(
            &stale,
            &desktop_core::plugins::rhino::bridge_control::BridgeReleaseIdentity::from_release(
                &release
            )
            .unwrap()
        ),
        Err(PluginError::AttachmentRejected)
    );
}

#[test]
fn native_peer_broker_rejects_wrong_identity_and_stale_disconnect() {
    let mut broker = broker();
    assert_eq!(
        broker.register(peer(1, "si_wrong_session")),
        Err(PluginError::AttachmentRejected)
    );

    broker.register(peer(1, "si_rhino_session")).unwrap();
    broker.register(peer(2, "si_rhino_session")).unwrap();
    assert!(broker.revoke(1).unwrap().is_none());
    let revoke_current = broker.revoke(2).unwrap().expect("current peer revocation");
    let value = serde_json::to_value(revoke_current).unwrap();
    assert_eq!(value["peerRevision"], 3);
    assert!(value["peer"].is_null());
}
