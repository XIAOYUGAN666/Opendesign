use opendesign_desktop_host::{
    commands::tool_runtime_state::{runtime_state_from_store, set_runtime_tool_enabled_in_store},
    services::tool_runtime_state_store::ToolRuntimeStateStore,
};

#[test]
fn runtime_state_command_reads_runtime_state_defaults() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));

    let snapshot = runtime_state_from_store(&runtime_store).expect("runtime state");

    assert!(snapshot.tools.iter().any(
        |tool| tool.tool_name == "web_search" && tool.provider_id == "opendesign-system"
    ));
}

#[test]
fn runtime_state_command_toggles_runtime_state() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));
    let initial = runtime_state_from_store(&runtime_store).expect("initial runtime");
    runtime_store.write(&initial).expect("persist defaults");

    let snapshot = set_runtime_tool_enabled_in_store(
        &runtime_store,
        "opendesign-system",
        "web_search",
        false,
    )
    .expect("toggle runtime tool");

    assert!(
        !snapshot
            .tools
            .iter()
            .find(|tool| tool.tool_name == "web_search")
            .expect("web search")
            .enabled
    );
}
