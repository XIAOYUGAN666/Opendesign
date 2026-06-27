use opendesign_desktop_host::{
    domain::provider_manifest::ProviderManifest,
    services::tool_runtime_state_store::ToolRuntimeStateStore,
};

fn manifest() -> ProviderManifest {
    serde_json::from_value(serde_json::json!({
        "id": "provider-a",
        "name": "Provider A",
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
                "capabilityId": "provider-a_software",
                "domain": "engineering_software",
                "resourceType": "desktop_software",
                "actions": ["read"],
                "risks": ["read"]
            }
        ],
        "tools": [
            {
                "name": "provider_a_read",
                "capabilityId": "provider-a_software",
                "action": "read",
                "risk": "read",
                "enabledByDefault": true,
                "description": "Read provider state."
            }
        ]
    }))
    .expect("manifest")
}

#[test]
fn runtime_state_defaults_include_system_tools() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));

    let runtime = runtime_store.read_or_default().expect("runtime state");

    assert_eq!(runtime.version, 1);
    assert!(runtime
        .providers
        .iter()
        .any(|provider| provider.provider_id == "opendesign-system"));
    assert!(runtime.tools.iter().any(|tool| {
        tool.tool_name == "web_search"
            && tool.capability_id == "web_search"
            && tool.provider_id == "opendesign-system"
            && !tool.enabled
            && tool.ui.placement.as_deref() == Some("toolbar")
    }));
}

#[test]
fn provider_manifest_registration_preserves_runtime_toggle() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));
    let manifest = manifest();

    runtime_store
        .register_manifest(&manifest, "stopped", None)
        .expect("initial runtime");
    runtime_store
        .set_runtime_tool_enabled("provider-a", "provider_a_read", false)
        .expect("disable runtime tool");
    let runtime = runtime_store
        .register_manifest(&manifest, "stopped", None)
        .expect("repeat registration");

    let tool = runtime
        .tools
        .iter()
        .find(|tool| tool.tool_name == "provider_a_read")
        .expect("runtime tool");
    assert!(!tool.enabled);
}
