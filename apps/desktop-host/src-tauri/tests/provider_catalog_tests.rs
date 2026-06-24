use std::{
    fs,
    path::{Path, PathBuf},
};

use opendesign_desktop_host::services::provider_catalog::list_provider_manifests_from;

fn write_manifest(root: &Path, provider_id: &str, capability_id: &str) {
    let provider_dir = root.join(provider_id);
    fs::create_dir_all(&provider_dir).expect("provider dir");
    fs::write(
        provider_dir.join("manifest.json"),
        serde_json::to_string_pretty(&serde_json::json!({
            "id": provider_id,
            "name": provider_id,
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
                    "actions": ["read"],
                    "risks": ["read"],
                    "profiles": {
                        "software": provider_id
                    }
                }
            ],
            "tools": [
                {
                    "name": format!("{provider_id}_read"),
                    "capabilityId": capability_id,
                    "action": "read",
                    "risk": "read",
                    "description": "Read state."
                }
            ]
        }))
        .expect("manifest json"),
    )
    .expect("write manifest");
}

#[test]
fn catalog_discovers_first_party_provider_manifests() {
    let temp = tempfile::tempdir().expect("temp");
    write_manifest(temp.path(), "provider-a", "a_software");
    write_manifest(temp.path(), "provider-b", "b_software");

    let providers = list_provider_manifests_from(temp.path()).expect("catalog");

    let ids: Vec<_> = providers
        .iter()
        .map(|provider| provider.id.as_str())
        .collect();
    assert_eq!(ids, ["provider-a", "provider-b"]);
}

#[test]
fn catalog_only_parses_manifest_files() {
    let temp = tempfile::tempdir().expect("temp");
    write_manifest(temp.path(), "provider-a", "a_software");
    fs::create_dir_all(temp.path().join("not-a-provider")).expect("other dir");
    fs::write(temp.path().join("not-a-provider").join("README.md"), "").expect("readme");

    let providers = list_provider_manifests_from(temp.path()).expect("catalog");

    assert_eq!(providers.len(), 1);
    assert_eq!(providers[0].id, "provider-a");
}

#[test]
fn catalog_reads_real_first_party_rfem_provider_manifest() {
    let root = PathBuf::from(env!("CARGO_MANIFEST_DIR")).join("../../../packages/mcp-servers");

    let providers = list_provider_manifests_from(&root).expect("catalog");

    let rfem = providers
        .iter()
        .find(|provider| provider.id == "dlubal-rfem-mcp_server")
        .expect("RFEM provider");
    assert_eq!(rfem.session_mode, "stateful");
    assert!(rfem.capabilities.iter().any(|capability| {
        capability.capability_id == "rfem_software"
            && capability.domain == "engineering_software"
            && capability.profiles["software"] == "rfem"
    }));
    assert!(rfem
        .tools
        .iter()
        .all(|tool| tool.capability_id == "rfem_software"));
}
