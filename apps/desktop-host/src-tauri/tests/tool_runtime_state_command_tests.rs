use opendesign_desktop_host::{
    commands::tool_runtime_state::{runtime_state_from_stores, set_runtime_tool_enabled_in_stores},
    services::{
        tool_registry_store::ToolRegistryStore, tool_runtime_state_store::ToolRuntimeStateStore,
    },
};

#[test]
fn runtime_state_command_projects_registry_tools() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_store = ToolRegistryStore::new(temp_dir.path().join("registry.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));

    let snapshot =
        runtime_state_from_stores(&registry_store, &runtime_store).expect("runtime state");

    assert!(snapshot.tools.iter().any(
        |tool| tool.tool_name == "web_search" && tool.provider_id == "opendesign-agent-native"
    ));
}

#[test]
fn runtime_state_command_toggles_runtime_state() {
    let temp_dir = tempfile::tempdir().expect("temp dir");
    let registry_store = ToolRegistryStore::new(temp_dir.path().join("registry.json"));
    let runtime_store = ToolRuntimeStateStore::new(temp_dir.path().join("runtime.json"));
    runtime_state_from_stores(&registry_store, &runtime_store).expect("initial runtime");

    let snapshot = set_runtime_tool_enabled_in_stores(
        &registry_store,
        &runtime_store,
        "opendesign-agent-native",
        "web_search",
        true,
    )
    .expect("toggle runtime tool");

    assert!(
        snapshot
            .tools
            .iter()
            .find(|tool| tool.tool_name == "web_search")
            .expect("web search")
            .enabled
    );
    assert!(
        !registry_store
            .read_or_default()
            .expect("registry")
            .tools
            .iter()
            .find(|tool| tool.name == "web_search")
            .expect("registry web search")
            .enabled
    );
}
