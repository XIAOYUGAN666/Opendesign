use std::fs;

use opendesign_desktop_host::{
    domain::provider_manifest::ProviderManifest,
    services::capability_registry_store::CapabilityRegistryStore,
};

fn manifest(provider_id: &str, capability_id: &str, software: &str) -> ProviderManifest {
    serde_json::from_value(serde_json::json!({
        "id": provider_id,
        "name": format!("{software} Provider"),
        "version": "0.1.0",
        "kind": "mcp",
        "execution": "mcp",
        "sessionMode": "stateful",
        "discoveryMode": "manifest",
        "transport": {
            "type": "streamable-http",
            "endpointMode": "managed-local"
        },
        "capabilities": [
            {
                "capabilityId": capability_id,
                "domain": "engineering_software",
                "resourceType": "desktop_software",
                "actions": ["read", "create", "update", "execute", "export"],
                "risks": ["read", "write", "external_effect", "expensive"],
                "profiles": {
                    "software": software
                }
            }
        ],
        "tools": [
            {
                "name": format!("{software}_get_active_model_info"),
                "capabilityId": capability_id,
                "action": "read",
                "risk": "read",
                "description": "Read active model metadata."
            }
        ]
    }))
    .expect("provider manifest")
}

#[test]
fn manifest_capability_metadata_is_persisted_unchanged() {
    let temp = tempfile::tempdir().expect("temp");
    let store = CapabilityRegistryStore::new(temp.path().join("current.json"));

    let snapshot = store
        .register_manifest(&manifest("provider-a", "timber_software", "timber"))
        .expect("registered");

    let capability = snapshot
        .capabilities
        .iter()
        .find(|capability| capability.capability_id == "timber_software")
        .expect("capability");
    assert_eq!(capability.provider_id, "provider-a");
    assert_eq!(capability.domain, "engineering_software");
    assert_eq!(capability.resource_type, "desktop_software");
    assert_eq!(
        capability.actions,
        ["read", "create", "update", "execute", "export"]
    );
    assert_eq!(
        capability.risks,
        ["read", "write", "external_effect", "expensive"]
    );
    assert_eq!(capability.execution, "mcp");
    assert_eq!(capability.profiles["software"], "timber");
}

#[test]
fn second_engineering_provider_registers_without_rfem_constants() {
    let temp = tempfile::tempdir().expect("temp");
    let store = CapabilityRegistryStore::new(temp.path().join("current.json"));

    store
        .register_manifest(&manifest("provider-a", "rfem_software", "rfem"))
        .expect("provider a");
    let snapshot = store
        .register_manifest(&manifest("provider-b", "timber_software", "timber"))
        .expect("provider b");

    assert!(snapshot
        .capabilities
        .iter()
        .any(|capability| capability.provider_id == "provider-a"));
    assert!(snapshot
        .capabilities
        .iter()
        .any(|capability| capability.provider_id == "provider-b"));
}

#[test]
fn duplicate_registration_is_idempotent() {
    let temp = tempfile::tempdir().expect("temp");
    let store = CapabilityRegistryStore::new(temp.path().join("current.json"));
    let manifest = manifest("provider-a", "timber_software", "timber");

    store.register_manifest(&manifest).expect("first");
    let snapshot = store.register_manifest(&manifest).expect("second");

    assert_eq!(
        snapshot
            .capabilities
            .iter()
            .filter(|capability| capability.provider_id == "provider-a")
            .count(),
        1
    );
}

#[test]
fn capability_id_conflict_across_providers_is_rejected() {
    let temp = tempfile::tempdir().expect("temp");
    let store = CapabilityRegistryStore::new(temp.path().join("current.json"));

    store
        .register_manifest(&manifest("provider-a", "shared_software", "a"))
        .expect("provider a");
    let error = store
        .register_manifest(&manifest("provider-b", "shared_software", "b"))
        .expect_err("conflict");

    assert!(error.to_string().contains("Capability conflict"));
}

#[test]
fn corrupted_capability_registry_rejects_startup() {
    let temp = tempfile::tempdir().expect("temp");
    let path = temp.path().join("current.json");
    fs::write(&path, "{not json").expect("corrupt file");
    let store = CapabilityRegistryStore::new(path);

    let error = store
        .register_manifest(&manifest("provider-a", "timber_software", "timber"))
        .expect_err("corrupt registry");

    assert!(error.to_string().contains("Invalid capability registry"));
}
