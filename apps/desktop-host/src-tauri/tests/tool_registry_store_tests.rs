use std::{fs, path::PathBuf};

use opendesign_desktop_host::{
    domain::mcp_manifest::McpManifest, services::tool_registry_store::ToolRegistryStore,
};

fn manifest() -> McpManifest {
    let path = PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("../../../packages/mcp-servers/dlubal-rfem/manifest.json");
    McpManifest::from_path(&path).expect("RFEM manifest")
}

#[test]
fn register_manifest_writes_final_provider_and_all_tools() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_path = temp_dir.path().join("current.json");
    let store = ToolRegistryStore::new(registry_path.clone());

    let snapshot = store
        .register_manifest(
            &manifest(),
            Some("http://127.0.0.1:8765/mcp".to_string()),
            "running",
        )
        .expect("snapshot");

    assert_eq!(snapshot.revision, 1);
    let provider = snapshot
        .providers
        .iter()
        .find(|provider| provider.id == "dlubal-rfem-mcp_server")
        .expect("rfem provider");
    assert_eq!(provider.name, "Dlubal RFEM");
    assert!(snapshot
        .providers
        .iter()
        .any(|provider| provider.id == "opendesign-agent-native"));
    let rfem_tools: Vec<_> = snapshot
        .tools
        .iter()
        .filter(|tool| tool.provider == "dlubal-rfem-mcp_server")
        .collect();
    assert_eq!(rfem_tools.len(), 18);
    assert!(rfem_tools.iter().all(|tool| tool.enabled));
    assert!(registry_path.exists());
}

#[test]
fn tool_toggle_persists_across_manifest_registration() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_path = temp_dir.path().join("current.json");
    let store = ToolRegistryStore::new(registry_path.clone());
    let manifest = manifest();
    store
        .register_manifest(&manifest, None, "stopped")
        .expect("initial registration");

    let disabled = store
        .set_tool_enabled(
            "dlubal-rfem-mcp_server",
            "dlubal_rfem_run_rfem_script",
            false,
        )
        .expect("disable tool");
    assert!(
        !disabled
            .tools
            .iter()
            .find(|tool| tool.name == "dlubal_rfem_run_rfem_script")
            .expect("script tool")
            .enabled
    );

    let restarted_store = ToolRegistryStore::new(registry_path);
    let registered = restarted_store
        .register_manifest(&manifest, None, "stopped")
        .expect("repeat registration");
    assert!(
        !registered
            .tools
            .iter()
            .find(|tool| tool.name == "dlubal_rfem_run_rfem_script")
            .expect("script tool")
            .enabled
    );
}

#[test]
fn registration_drops_legacy_provider_alias_without_migrating_state() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_path = temp_dir.path().join("current.json");
    fs::write(
        &registry_path,
        r#"{
          "revision": 4,
          "updatedAt": "2026-06-21T00:00:00Z",
          "providers": [{"id":"dlubal-rfem","kind":"mcp","status":"stopped"}],
          "tools": [{
            "name":"dlubal_rfem_run_rfem_script",
            "provider":"dlubal-rfem",
            "kind":"mcp",
            "risk":"execute",
            "enabled":false,
            "interrupt":{"required":true,"allowedDecisions":["approve","reject"],"description":"Confirm"}
          }]
        }"#,
    )
    .expect("legacy snapshot");

    let snapshot = ToolRegistryStore::new(registry_path)
        .register_manifest(&manifest(), None, "stopped")
        .expect("registration");

    assert!(snapshot
        .providers
        .iter()
        .all(|item| item.id != "dlubal-rfem"));
    assert!(snapshot
        .tools
        .iter()
        .all(|item| item.provider != "dlubal-rfem"));
    assert!(snapshot
        .tools
        .iter()
        .find(|tool| tool.name == "dlubal_rfem_run_rfem_script")
        .expect("script tool")
        .enabled);
}

#[test]
fn toggle_rejects_unknown_provider_or_tool() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let store = ToolRegistryStore::new(temp_dir.path().join("current.json"));
    store
        .register_manifest(&manifest(), None, "stopped")
        .expect("registration");

    let error = store
        .set_tool_enabled("dlubal-rfem-mcp_server", "unknown.tool", false)
        .expect_err("unknown tool must fail");

    assert!(error.to_string().contains("Unknown tool"));
}

#[test]
fn registry_write_does_not_leave_temporary_files() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let store = ToolRegistryStore::new(temp_dir.path().join("nested/current.json"));

    store
        .register_manifest(&manifest(), None, "installed")
        .expect("registration");

    let parent = temp_dir.path().join("nested");
    assert_eq!(
        fs::read_dir(parent)
            .expect("read registry directory")
            .filter_map(Result::ok)
            .filter(|entry| entry.path().extension().is_some_and(|ext| ext == "tmp"))
            .count(),
        0
    );
}
