use opendesign_desktop_host::services::tool_registry_store::ToolRegistryStore;

#[test]
fn register_rfem_running_writes_snapshot_with_tools() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_path = temp_dir.path().join("current.json");
    let store = ToolRegistryStore::new(registry_path.clone());

    let snapshot = store
        .register_rfem_running("http://127.0.0.1:8765/mcp".to_string())
        .expect("snapshot");

    assert_eq!(snapshot.revision, 1);
    assert_eq!(snapshot.providers[0].id, "dlubal-rfem");
    assert_eq!(snapshot.tools.len(), 2);
    assert!(registry_path.exists());
}
